// The router: what the stage shows, off the address, and the address off what
// it shows. Only the browser changes the address, so a click moves the stage
// at once, before the server hears of it.
//
//   /c/<path>?<params>     the Cell at that path. Names are the server's, so it
//                          says which one that is (`address.find`), and until
//                          then it is pending
//   /id/<id>?<params>      the Cell with that id. What every link in the app is.
//                          Once it shows, the address is rewritten to its path,
//                          and again when it is renamed or moved
//   /d/<desk>/<item>       an item of a desk. /d/<desk> is its first one
//
// "/" is the start: the first Page, as the server says it. Anything else is
// missing, and says so where it is.
//
// A link that is followed in a pane of a desk changes the desk and not the
// address (`navigate`). Which pane of a strip has the focus is of this window
// alone. What a click on a link does is ./open.ts.
//
// The two that speak with the server of all this, ./address.ts and
// ./openList.ts, are apart from it.

import { type Entry, History } from "@nustackdev/ui-kit";
import { useSyncExternalStore } from "react";
import * as M from "../desk/model";
import { revealViewer } from "../viewer/reveal";
import { changeDesk, type Desks, knownDesks, onDesks } from "./desks";
import { cellHref, type Item, type Link, type Params } from "./wire";

/** What the stage shows. */
export type Route =
	/** The server has not said yet which Cell the address names, or what is on the desk. */
	| { kind: "pending" }
	/** The address names none. "/" is that of a space with no Pages. */
	| { kind: "missing"; address: string }
	/** One Cell, which fills it. */
	| { kind: "solo"; cell: string; params: Params }
	/** An item of a desk. `focus` is the Cell of the pane that has it, and of a Cell alone that one. */
	| { kind: "item"; desk: string; item: Item; focus: string }
	/** A desk with nothing on it. */
	| { kind: "desk"; desk: string };

/** What a pathname names. `address` is spelled one way, whatever way it came. */
export type Shape =
	| { kind: "root"; address: "/" }
	| { kind: "cell"; cell: string }
	| { kind: "path"; address: string }
	/** `item` is "" for the first one. */
	| { kind: "desk"; desk: string; item: string }
	| { kind: "none" };

// -- Addresses ----------------------------------------------------------------

function decode(raw: string): string | null {
	try {
		return decodeURIComponent(raw);
	} catch {
		return null;
	}
}

/** What `pathname` names, by its shape alone. */
export function shapeOf(pathname: string): Shape {
	const parts = pathname.split("/").filter(Boolean).map(decode);
	if (parts.length === 0) return { kind: "root", address: "/" };
	if (parts.includes(null)) return { kind: "none" };
	const names = parts.slice(1) as string[];
	if (parts[0] === "d" && (names.length === 1 || names.length === 2))
		return { kind: "desk", desk: names[0], item: names[1] ?? "" };
	if (parts[0] === "id" && names.length === 1) return { kind: "cell", cell: names[0] };
	if (parts[0] === "c") return { kind: "path", address: pathHref(names) };
	return { kind: "none" };
}

/** What the server is asked about at `pathname`, "" for nothing. */
export function askedAt(pathname: string): string {
	const shape = shapeOf(pathname);
	return "address" in shape ? shape.address : "";
}

/** The address of a Cell by its path: its names from the top, none for the root. */
export function pathHref(names: readonly string[]): string {
	return `/c/${names.map(encodeURIComponent).join("/")}`;
}

export function deskHref(desk: string, item = ""): string {
	return `/${["d", desk, item].filter(Boolean).map(encodeURIComponent).join("/")}`;
}

// -- What it knows --------------------------------------------------------------

/** The address that shows, and the Cell the server says it names, "" for none. */
let named: { address: string; cell: string } | null = null;

/** The link that waits for the server to say which Cell it names. */
let waiting: { address: string; then: (cell: string) => void } | null = null;

/** By item, the Cell of the pane that had the focus last. */
const focusOf = new Map<string, string>();

const itemKey = (desk: string, item: string) => deskHref(desk, item);

/** The server's answer: the Cell that `address` names, "" for none. */
export function setFound(address: string, cell: string): void {
	if (waiting?.address === address) {
		const { then } = waiting;
		waiting = null;
		then(cell);
	}
	// The window may have gone on.
	if (askedAt(History.current().path) !== address) return;
	named = { address, cell };
	changed();
}

// -- The route --------------------------------------------------------------------

function byAddress(address: string, params: Params): Route {
	if (named?.address !== address) return { kind: "pending" };
	return named.cell ? { kind: "solo", cell: named.cell, params } : { kind: "missing", address };
}

function onDesk(desk: string, id: string, address: string): Route {
	const desks = knownDesks();
	if (!desks) return { kind: "pending" };
	const held = desks[desk];
	if (held && !held.items.length && !id) return { kind: "desk", desk };
	const item = held && (id ? M.itemOf(held, id) : held.items[0]);
	if (!item) return { kind: "missing", address };
	const cells = M.shownLinks(item).map((link) => link.cell);
	const focus = focusOf.get(itemKey(desk, item.id)) ?? "";
	return { kind: "item", desk, item, focus: cells.includes(focus) ? focus : cells[0] };
}

/** What the stage shows at `entry`. */
export function resolve({ path, query }: Pick<Entry, "path" | "query">): Route {
	const shape = shapeOf(path);
	switch (shape.kind) {
		case "cell":
			return { kind: "solo", cell: shape.cell, params: query };
		case "root":
		case "path":
			return byAddress(shape.address, query);
		case "desk":
			return onDesk(shape.desk, shape.item, path);
		default:
			return { kind: "missing", address: path };
	}
}

const same = (a: Route, b: Route) => JSON.stringify(a) === JSON.stringify(b);

let version = 0;
let read: { entry: Entry; version: number; route: Route } | null = null;

/** What the stage shows now. Not a hook: for a handler. The same object until it is another. */
export function currentRoute(): Route {
	const entry = History.current();
	if (read?.entry === entry && read.version === version) return read.route;
	const route = resolve(entry);
	read = { entry, version, route: read && same(read.route, route) ? read.route : route };
	return read.route;
}

/** All that the stage shows at `route`, each Cell once. */
export function linksOf(route: Route): Link[] {
	if (route.kind === "solo") return [{ cell: route.cell, params: route.params }];
	return route.kind === "item" ? M.shownLinks(route.item) : [];
}

/** The Cell you are on, "" for none. */
export function focusedCell(): string {
	const route = currentRoute();
	if (route.kind === "item") return route.focus;
	return route.kind === "solo" ? route.cell : "";
}

/** Whether the stage shows `cell` while you are on another one. */
export function showsBesides(cell: string): boolean {
	return focusedCell() !== cell && linksOf(currentRoute()).some((link) => link.cell === cell);
}

/** The params `cell` shows with, none when it doesn't show. */
export function paramsOf(cell: string): Params {
	return linksOf(currentRoute()).find((link) => link.cell === cell)?.params ?? {};
}

/** The desk you are on, "" for none. */
export function currentDesk(): string {
	const route = currentRoute();
	return route.kind === "item" || route.kind === "desk" ? route.desk : "";
}

const readers = new Set<() => void>();

function changed(): void {
	version++;
	for (const cb of [...readers]) cb();
}

History.subscribe(({ entry }) => {
	if (askedAt(entry.path) !== named?.address) named = null;
	changed();
});

/** What this window shows of a desk is gone, here or in another window: on to what is left. */
function leaveGone(was: Desks | null): void {
	const shape = shapeOf(History.current().path);
	const now = knownDesks();
	if (shape.kind !== "desk" || !was?.[shape.desk] || !now) return;
	// An address that never led anywhere stays, and says so.
	const { desk, item } = shape;
	if (!now[desk]) History.replace("/");
	else if (M.itemOf(was[desk], item) && !M.itemOf(now[desk], item)) History.replace(deskHref(desk));
}

onDesks((was) => {
	leaveGone(was);
	changed();
});

function subscribe(cb: () => void): () => void {
	readers.add(cb);
	return () => readers.delete(cb);
}

export function useRoute(): Route {
	return useSyncExternalStore(subscribe, currentRoute);
}

export function useFocusedCell(): string {
	return useSyncExternalStore(subscribe, focusedCell);
}

// -- Moving -------------------------------------------------------------------------

/**
 * `cell` is on the stage, at the path `names`: the address says so. Again when
 * it is renamed or moved.
 */
export function showPath(cell: string, names: readonly string[]): void {
	const route = currentRoute();
	if (route.kind !== "solo" || route.cell !== cell) return;
	const address = pathHref(names);
	named = { address, cell };
	const { path, url } = History.current();
	if (path !== address) History.replace(address + url.slice(path.length));
}

/** One Cell by itself. Nothing when it shows so already. */
export function openSolo(link: Link): void {
	if (!same(currentRoute(), { kind: "solo", ...link }))
		History.push(cellHref(link.cell, link.params));
}

/** An item of a desk. Nothing when it shows already. */
export function openItem(desk: string, item: string): void {
	const route = currentRoute();
	if (route.kind !== "item" || route.desk !== desk || route.item.id !== item)
		History.push(deskHref(desk, item));
}

/** A desk: its first item. */
export function openDesk(desk: string): void {
	const first = knownDesks()?.[desk]?.items[0];
	if (first) openItem(desk, first.id);
	else if (currentDesk() !== desk) History.push(deskHref(desk));
}

/** Give a pane of a strip the focus. */
export function focusPane(desk: string, item: string, cell: string): void {
	const key = itemKey(desk, item);
	if (focusOf.get(key) === cell) return;
	focusOf.set(key, cell);
	changed();
}

/** An item of a desk, with the focus on the pane that shows `cell`, and that pane in view. */
export function openPane(desk: string, item: string, cell: string): void {
	focusPane(desk, item, cell);
	openItem(desk, item);
	revealViewer(cell);
}

/** Do a move that says where the focus goes. */
export function landOn(desk: string, item: string, landed: M.Landed): void {
	if (landed.focus) focusPane(desk, item, landed.focus);
	changeDesk(desk, () => landed.desk);
	if (landed.focus && currentDesk() === desk) revealViewer(landed.focus);
}

/** Follow `link` in the Viewer of `from`: a pane of a desk shows it in its place, else it shows by itself. */
export function navigate(link: Link, from: string): void {
	const route = currentRoute();
	const desk = route.kind === "item" ? knownDesks()?.[route.desk] : undefined;
	if (route.kind !== "item" || !desk || !linksOf(route).some((held) => held.cell === from))
		openSolo(link);
	else landOn(route.desk, route.item.id, M.navigate(desk, route.item.id, link, from));
}

/** `then`, once the server says which Cell `address` names, "" for none. */
export function whenFound(address: string, then: (cell: string) => void): void {
	waiting = { address, then };
}

/** Forget all of it, as a new window does. For tests. */
export function resetRouter(): void {
	named = null;
	waiting = null;
	focusOf.clear();
	changed();
}
