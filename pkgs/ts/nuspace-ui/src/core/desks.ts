// The desks of the space, as this window has them.
//
// The server sends each desk whole, as a prop of the node `desks`, whenever
// anything on it changes, and their order. A change made here shows at once
// and then goes to the server, which writes it and sends the desk back, to all
// windows. So what comes back is often what this window had some clicks ago:
// what it wrote is kept (`sent`) until it is heard, and an older one of those
// never undoes a newer one. Anything else is somebody else's, or how it really
// is after the server refused a change, and wins.
//
// The moves themselves are ../desk/model.ts, and what the stage does when the
// desk it shows changes is ./router.ts.

import { nodeAt, tree } from "@nustackdev/ui-kit";
import { useSyncExternalStore } from "react";
import {
	type CellItem,
	DESKS,
	type Desk,
	type DesksProps,
	deskProp,
	emitDesks,
	type Item,
	type ItemsWrite,
	type KeptItem,
} from "./wire";

export type Desks = Readonly<Record<string, Desk>>;

/** All of them by id, null until the server has said each. */
let desks: Desks | null = null;
let order: readonly string[] = [];

/** By prop, what this window wrote and has not heard yet, oldest first. */
const sent = new Map<string, string[]>();
/** By prop, what was heard last. The same object says nothing new. */
let heard: Record<string, unknown> = {};

const ORDER = "order";

const readers = new Set<(was: Desks | null) => void>();

function show(next: Desks | null, nextOrder: readonly string[]): void {
	const was = desks;
	desks = next;
	order = nextOrder;
	for (const cb of [...readers]) cb(was);
}

// -- What the server says --------------------------------------------------------

/** Whether what came for `prop` is no more than something this window wrote. */
function isOwn(prop: string, value: unknown): boolean {
	const waits = sent.get(prop) ?? [];
	const at = waits.lastIndexOf(JSON.stringify(value));
	const left = at < 0 ? [] : waits.slice(at + 1);
	if (left.length) sent.set(prop, left);
	else sent.delete(prop);
	return at >= 0;
}

function hear(): void {
	const props = (nodeAt(DESKS)?.props ?? {}) as DesksProps;
	const said = props.order;
	// Another session has heard nothing of this one.
	if (!said) {
		sent.clear();
		heard = {};
		if (desks) show(null, []);
		return;
	}
	const known = said.every((id) => props[deskProp(id)] !== undefined);
	if (!desks && !known) return;
	const next: Record<string, Desk> = { ...desks };
	let nextOrder = order;
	for (const [prop, value] of Object.entries(props)) {
		if (heard[prop] === value || isOwn(prop, value)) continue;
		if (prop === ORDER) nextOrder = value as string[];
		else if (value) next[prop.slice(deskProp("").length)] = value as Desk;
		else delete next[prop.slice(deskProp("").length)];
	}
	heard = { ...props };
	show(next, nextOrder);
}

tree.subscribe(DESKS, hear, "node");

// -- Reading -------------------------------------------------------------------

/** The desks now, null before they are known. Not a hook: for a handler. */
export function knownDesks(): Desks | null {
	return desks;
}

/** The ids of the desks, as the sidebar has them. One can be there before its desk is. */
export function deskOrder(): readonly string[] {
	return order;
}

/** Hear every change, with how the desks were before. */
export function onDesks(cb: (was: Desks | null) => void): () => void {
	readers.add(cb);
	return () => readers.delete(cb);
}

export function useDesks(): Desks | null {
	return useSyncExternalStore(onDesks, knownDesks);
}

export function useDeskOrder(): readonly string[] {
	return useSyncExternalStore(onDesks, deskOrder);
}

// -- Writing --------------------------------------------------------------------

function wrote(prop: string, value: unknown): void {
	sent.set(prop, [...(sent.get(prop) ?? []), JSON.stringify(value)]);
}

function kept(item: Item): KeptItem {
	const { id: _, ...rest } = item;
	return rest as Omit<CellItem, "id">;
}

/** What changed between two versions of the items of one desk, null for nothing. */
export function itemsWrite(desk: string, was: Desk, now: Desk): ItemsWrite | null {
	const before = new Map(was.items.map((i) => [i.id, JSON.stringify(kept(i))]));
	const sets: ItemsWrite["sets"] = {};
	for (const item of now.items)
		if (before.get(item.id) !== JSON.stringify(kept(item))) sets[item.id] = kept(item);
	const order = now.items.map((i) => i.id);
	const deletes = [...before.keys()].filter((id) => !order.includes(id));
	const same = !Object.keys(sets).length && order.join() === [...before.keys()].join();
	return same ? null : { desk, sets, deletes, order };
}

/** Write these desks, new or changed: one drag can change two. */
export function writeDesks(changes: Desks): void {
	if (!desks) return;
	const was = desks;
	const changed = Object.entries(changes).filter(([id, desk]) => was[id] !== desk);
	const fresh = changed.filter(([id]) => !was[id]).map(([id]) => id);
	if (!changed.length) return;
	const nextOrder = [...order, ...fresh];
	for (const [id, desk] of changed) wrote(deskProp(id), desk);
	if (fresh.length) wrote(ORDER, nextOrder);
	show({ ...was, ...changes }, nextOrder);
	const writes: ItemsWrite[] = [];
	for (const [id, desk] of changed) {
		const before = was[id];
		if (!before) emitDesks("desk.create", { desk: id, ...desk });
		else if (before.name !== desk.name) emitDesks("desk.rename", { desk: id, name: desk.name });
		const write = before && itemsWrite(id, before, desk);
		if (write) writes.push(write);
	}
	if (writes.length) emitDesks("items.write", { writes });
}

/** Do `move` on one desk. Nothing for one that is gone, or a move that changes nothing. */
export function changeDesk(id: string, move: (desk: Desk) => Desk): void {
	const desk = desks?.[id];
	if (desk) writeDesks({ [id]: move(desk) });
}

export function deleteDesk(id: string): void {
	if (!desks?.[id]) return;
	const { [id]: _, ...left } = desks;
	const nextOrder = order.filter((one) => one !== id);
	wrote(deskProp(id), null);
	wrote(ORDER, nextOrder);
	show(left, nextOrder);
	emitDesks("desk.delete", { desk: id });
}

/** Put a desk right before `before`, last for "". */
export function moveDesk(id: string, before: string): void {
	const rest = order.filter((one) => one !== id);
	const at = rest.indexOf(before);
	const place = at < 0 ? rest.length : at;
	const nextOrder = [...rest.slice(0, place), id, ...rest.slice(place)];
	if (nextOrder.join() === order.join()) return;
	wrote(ORDER, nextOrder);
	show(desks, nextOrder);
	emitDesks("desk.move", { desk: id, before });
}
