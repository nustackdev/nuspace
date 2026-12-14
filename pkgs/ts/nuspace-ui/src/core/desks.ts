// The browser side of desks and roles (the task's contract.md).
//
// In: the `DesksRef` node (../refs/desks.ts) ships each desk on its own,
// `set_desk {desk_id, desk}` (the desk whole, again whenever anything in it
// changes) and `drop_desk {desk_id}` (deleted), the desks' sidebar order by
// change (`desks.insert`, `.remove`, `.clear`, ./lists.ts) and `set_roles`
// (home, settings, search). Desks are kept by id and drawn in the order's
// order; an id in the order with no desk yet is skipped until it lands, as a
// desk and its place may arrive in any order. `desks.clear` comes as the
// follower starts: desks are known from then. Desks and roles go on to the
// router (`setDesks`, `setRoles`), which is what the tab shows. The title and icon of a plane on a desk are the
// space store's (../space/store.ts, read by ./looks.ts), as everywhere. The
// shipped desk is the truth, this tab's own echo included: last write wins.
//
// Out: a desk move in the router writes the desk here at once and hands it
// to `onDeskWrite`, which lands in `push` below. A desk the server does not
// have yet goes out as `desk.create`, whole. Otherwise only what changed
// goes: a new name as `desk.rename`, the items as `items.write` (the items
// set or added, the ids gone, and the new order). Every desk written in one
// tick goes in one `items.write`, so a drag between desks is one commit on
// the server. A create is "pending" until a `set_desk` carries its id, so a
// second move before the echo is a write, not a second create, and the desk
// stays on screen while it waits. A desk the router closes comes through
// `onDeskDelete` and goes out as `desk.delete`.
//
// Desks are read in the items shape only (plane items and strips, each with
// its original and recent links): a desk stored in an older shape (`strips`,
// top level `columns`) is skipped on read.
//
// The ops go through the node's own path, taken from the write that fed it
// (the node is found by type, like the other regions). Nothing is sent
// before the first feed: there is no desk to write before then.

import { KeyedOrder, type Path } from "@nustackdev/ui-core";
import { useSyncExternalStore } from "react";
import type { Desk, Item, PlaneItem, Strip } from "../desk/model";
import { readDesk } from "../desk/model";
import { applyList } from "./lists";
import { onDeskDelete, onDeskWrite, setDesks, setRoles } from "./router";
import { notifyOp } from "./wire";

/** The roles the shell resolves through. */
export const ROLES = ["home", "settings", "search"] as const;
export type Role = (typeof ROLES)[number];
export type Roles = Record<Role, string>;

/** An item as the server stores it: its id is the key, not in the value. */
export type StoredItem = Omit<PlaneItem, "id"> | Omit<Strip, "id">;

/** One desk's item writes: set or added, gone, and the ids in their new order. */
export type ItemsWrite = {
	desk_id: string;
	sets: Record<string, StoredItem>;
	deletes: string[];
	order: string[];
};

/** The ops on the `DesksRef` node, by name, with their payloads. */
export type DeskOps = {
	"desk.create": { desk_id: string; desk: Desk };
	"desk.rename": { desk_id: string; name: string };
	"desk.delete": { desk_id: string };
	"desk.move": { desk_id: string; before: string };
	"items.write": { writes: ItemsWrite[] };
	"role.set": { role: Role; plane_id: string };
};

let at: Path | null = null;
/** Every desk shipped, by id. Null until the desks' follower started. */
let shipped: Record<string, Desk> | null = null;
/** Desks this tab created that no `set_desk` has carried yet. */
const pending = new Map<string, Desk>();
/** What the tab knows: shipped, plus pending creates, plus its own writes since. */
let desks: Record<string, Desk> | null = null;
let roles: Roles | null = null;
/** The desks' sidebar order as shipped, by change. */
const shippedOrder = new KeyedOrder();
/** The order drawn from: the shipped one, or this tab's own move since. */
let order: string[] = [];
/** The desk ids to draw: `order` first, then this tab's creates it misses (before their echo). */
let ids: string[] = [];

function reorder(): void {
	const known = desks ?? {};
	const next = order.filter((id) => Object.hasOwn(known, id));
	const placed = new Set(next);
	for (const id of pending.keys()) if (!placed.has(id)) next.push(id);
	if (next.length !== ids.length || next.some((id, i) => id !== ids[i])) ids = next;
}

const readers = new Set<() => void>();

function emit(): void {
	for (const fn of [...readers]) fn();
}

function subscribe(cb: () => void): () => void {
	readers.add(cb);
	return () => readers.delete(cb);
}

function send<K extends keyof DeskOps & string>(op: K, args: DeskOps[K]): void {
	if (at) notifyOp<DeskOps, K>(at, op, args);
}

function stored(item: Item): StoredItem {
	const { id: _, ...rest } = item;
	return rest;
}

/**
 * What changed between two versions of one desk's items, as one write, or
 * null for nothing. Pure.
 */
export function itemsWrite(id: string, was: Desk, now: Desk): ItemsWrite | null {
	const before = new Map(was.items.map((i) => [i.id, JSON.stringify(stored(i))]));
	const sets: Record<string, StoredItem> = {};
	for (const item of now.items) {
		const value = stored(item);
		if (before.get(item.id) !== JSON.stringify(value)) sets[item.id] = value;
	}
	const kept = new Set(now.items.map((i) => i.id));
	const deletes = was.items.map((i) => i.id).filter((i) => !kept.has(i));
	const order = now.items.map((i) => i.id);
	// Where the server would put them with no order: the old ones in place, new ones last.
	const placed = was.items.map((i) => i.id).filter((i) => kept.has(i));
	for (const i of order) if (!before.has(i)) placed.push(i);
	const moved = placed.some((i, at) => i !== order[at]);
	if (!Object.keys(sets).length && !deletes.length && !moved) return null;
	return { desk_id: id, sets, deletes, order };
}

/** The desks written this tick, each as it was before the first write. Flushed as one `items.write`. */
const batch = new Map<string, Desk>();

function flush(): void {
	const writes: ItemsWrite[] = [];
	for (const [id, was] of batch) {
		const now = desks?.[id];
		if (!now) continue;
		if (now.name !== was.name) send("desk.rename", { desk_id: id, name: now.name });
		const write = itemsWrite(id, was, now);
		if (write) writes.push(write);
	}
	batch.clear();
	if (writes.length) send("items.write", { writes });
}

/** A desk this tab wrote, on its way to the store. */
function push(id: string, desk: Desk): void {
	const known = !!shipped?.[id] || pending.has(id);
	const was = desks?.[id];
	if (!known || pending.has(id)) pending.set(id, desk);
	desks = { ...(desks ?? {}), [id]: desk };
	reorder();
	emit();
	if (!known) {
		send("desk.create", { desk_id: id, desk });
		return;
	}
	if (!was) return;
	if (!batch.size) queueMicrotask(flush);
	if (!batch.has(id)) batch.set(id, was);
}

/** What the tab knows now: the shipped desks, over this tab's creates not shipped yet. */
function known(): void {
	// A create is shipped once its desk and its place both landed.
	for (const id of [...pending.keys()])
		if (shipped?.[id] && shippedOrder.has(id)) pending.delete(id);
	desks = { ...Object.fromEntries(pending), ...(shipped ?? {}) };
	reorder();
	setDesks(desks);
	emit();
}

function readRoles(raw: unknown): Roles | null {
	if (!raw || typeof raw !== "object") return null;
	const r = raw as Record<string, unknown>;
	const out = {} as Roles;
	for (const role of ROLES) out[role] = typeof r[role] === "string" ? (r[role] as string) : "";
	return out;
}

/**
 * One write on the `DesksRef` node at `path`. Pure apart from the stores it
 * feeds (this module's and the router's), so it is testable.
 */
export function applyDesksWrite(path: Path | null, payload: unknown): void {
	if (path) at = path;
	// Idempotent: the router keeps sets, so these bind once, and again after a reset.
	onDeskWrite(push);
	onDeskDelete(deleteDesk);
	const p = (payload ?? {}) as Record<string, unknown>;
	const op = String(p.op ?? "");
	const id = typeof p.desk_id === "string" ? p.desk_id : "";
	if (op === "set_desk") {
		const desk = id ? readDesk(p.desk) : null;
		if (!id || !desk) return;
		shipped = { ...(shipped ?? {}), [id]: desk };
		known();
	} else if (op === "drop_desk") {
		if (!id || !shipped?.[id]) return;
		const { [id]: _, ...rest } = shipped;
		shipped = rest;
		known();
	} else if (op === "desks.insert" || op === "desks.remove" || op === "desks.clear") {
		if (op === "desks.clear") shipped ??= {};
		if (applyList(shippedOrder, op.slice("desks.".length), p)) return;
		order = [...shippedOrder];
		known();
	} else if (op === "set_roles") {
		roles = readRoles(p.roles);
		setRoles(roles);
		emit();
	}
}

// -- Reads --------------------------------------------------------------------

/** Every desk this tab knows, by id. Null until the desks' follower started. */
export function useDesks(): Record<string, Desk> | null {
	return useSyncExternalStore(
		subscribe,
		() => desks,
		() => desks,
	);
}

/** The desk ids in the sidebar's order, as the sidebar draws them. Empty until desks land. */
export function useDeskOrder(): string[] {
	return useSyncExternalStore(
		subscribe,
		() => ids,
		() => ids,
	);
}

/** The desk ids in order now, outside a render. */
export function deskOrder(): string[] {
	return ids;
}

/** The roles, role to plane id. Null until the first `set_roles`. */
export function useRoles(): Roles | null {
	return useSyncExternalStore(
		subscribe,
		() => roles,
		() => roles,
	);
}

/** The roles now, outside a render. */
export function currentRoles(): Roles | null {
	return roles;
}

// -- Writes -------------------------------------------------------------------

/**
 * Delete a desk. Gone here at once; the next `drop_desk` is the store's word.
 * The router's `closeDesk` is the way in from the ui: it also moves a tab on
 * the desk.
 */
export function deleteDesk(id: string): void {
	pending.delete(id);
	batch.delete(id);
	if (desks?.[id]) {
		const { [id]: _, ...rest } = desks;
		desks = rest;
		reorder();
		setDesks(desks);
		emit();
	}
	send("desk.delete", { desk_id: id });
}

/**
 * Move desk `id` in the sidebar's order, in front of desk `before`, last for
 * `""`. Moved here at once; the next `desks.*` change is the store's word.
 */
export function moveDesk(id: string, before: string): void {
	if (id === before) return;
	const rest = ids.filter((d) => d !== id);
	const at = before ? rest.indexOf(before) : -1;
	rest.splice(at < 0 ? rest.length : at, 0, id);
	if (rest.every((d, i) => d === ids[i])) return;
	order = rest;
	reorder();
	emit();
	send("desk.move", { desk_id: id, before });
}

/** Point a role at a plane. */
export function setRole(role: Role, planeId: string): void {
	send("role.set", { role, plane_id: planeId });
}

/** Forget everything. Tests only. */
export function resetDesks(): void {
	at = null;
	shipped = null;
	pending.clear();
	batch.clear();
	desks = null;
	roles = null;
	order = [];
	ids = [];
	for (const id of [...shippedOrder]) shippedOrder.delete(id);
	emit();
}
