// The router: what the stage shows, off the address, and the address off what
// it shows. Only the browser changes the address, so a click moves the stage
// at once, before the server hears of it.
//
//   /c/@<id>?<params>            a Cell by its id. What every link in the app
//                                is, as neither a rename nor a move breaks it
//   /c/<name>/<name>?<params>    a Cell by its path, as the address says it
//                                once the Cell is on the screen. Names are the
//                                server's, so it says which one that is
//                                (`address.find`), and until then it is pending
//   /d/<desk>/<item>             an item of a desk. /d/<desk> is its first one
//   /                            the Cell this window showed last by itself,
//                                else what the server says: the first Page
//
// Anything else is missing, and says so where it is. What the server has
// answered is kept, so Back and a link to a path don't ask again.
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
import { cellHref, type Item, type Link, type Params, withQuery } from "./wire";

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
	if (parts[0] !== "c") return { kind: "none" };
	if (names.length === 1 && /^@./.test(names[0])) return { kind: "cell", cell: names[0].slice(1) };
	return { kind: "path", address: pathHref(names) };
}

/** The address of a Cell by its path: its names from the top, none for the root. */
export function pathHref(names: readonly string[]): string {
	return `/c/${names.map(encodeURIComponent).join("/")}`;
}

export function deskHref(desk: string, item = ""): string {
	return `/${["d", desk, item].filter(Boolean).map(encodeURIComponent).join("/")}`;
}

// -- What it knows --------------------------------------------------------------

/** By address, the Cell the server says it names, "" for none. */
const found = new Map<string, string>();

const LAST = "nuspace.last";

/** By item, the Cell of the pane that had the focus last. */
const focusOf = new Map<string, string>();

const itemKey = (desk: string, item: string) => deskHref(desk, item);

/** The Cell that the stage showed last by itself in this window, also after a reload. */
let last: Link | null = readLast();

function readLast(): Link | null {
	try {
		return JSON.parse(window.sessionStorage.getItem(LAST) ?? "null");
	} catch {
		return null;
	}
}

function setLast(next: Link | null): void {
	last = next;
	try {
		window.sessionStorage.setItem(LAST, JSON.stringify(next));
	} catch {
		// Storage is off: it lasts as long as the page.
	}
}

/** The server's answer: the Cell that `address` names, "" for none. */
export function setFound(address: string, cell: string): void {
	// What "/" is may be another one the next time.
	if (address === "/" && shapeOf(History.current().path).kind !== "root") return;
	// One that is taken out may come back, so it stays what it was.
	if (found.get(address) === cell || (!cell && found.get(address))) return;
	found.set(address, cell);
	changed();
}

/** Ask again for what led nowhere: another server may know it. */
export function forgetNowhere(): void {
	for (const [address, cell] of found) if (!cell) found.delete(address);
	changed();
}

/** A Cell that isn't in the space any more is nothing to come back to. */
export function forgetLast(cell: string): void {
	if (last?.cell !== cell) return;
	setLast(null);
	changed();
}

// -- The route --------------------------------------------------------------------

function byAddress(address: string, params: Params): Route {
	const cell = found.get(address);
	if (cell === undefined) return { kind: "pending" };
	return cell ? { kind: "solo", cell, params } : { kind: "missing", address };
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
		case "path":
			return byAddress(shape.address, query);
		case "desk":
			return onDesk(shape.desk, shape.item, path);
		case "root":
			return last ? { kind: "solo", ...last } : byAddress("/", query);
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
	if (shapeOf(entry.path).kind !== "root") found.delete("/");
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
 * `cell` is on the stage, at the path `names`: the address says so, and it is
 * what "/" comes back to. Again when it is renamed or moved. An address that it
 * had before is asked for the next time, as it may name another one by then.
 */
export function showPath(cell: string, names: readonly string[]): void {
	const route = currentRoute();
	if (route.kind !== "solo" || route.cell !== cell) return;
	const address = pathHref(names);
	for (const [was, id] of found) if (id === cell && was !== address) found.delete(was);
	found.set(address, cell);
	const { path, url, hash } = History.current();
	const shape = shapeOf(path);
	if (shape.kind === "root") History.replace(withQuery(address, route.params) + hash);
	else if (shape.kind !== "path" || shape.address !== address)
		History.replace(address + url.slice(path.length));
	setLast({ cell, params: route.params });
}

/** One Cell by itself. Nothing when it shows so already. */
export function openSolo(link: Link): void {
	if (!same(currentRoute(), { kind: "solo", ...link }))
		History.push(cellHref(link.cell, link.params));
}

/** Leave what the stage shows for the first Page: "/", which doesn't come back to it. */
export function openHome(): void {
	setLast(null);
	History.push("/");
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

/** `then`, once it is known which Cell `address` names, "" for none. */
export function whenFound(address: string, then: (cell: string) => void): void {
	const now = () => {
		const cell = found.get(address);
		if (cell === undefined) return;
		readers.delete(now);
		then(cell);
	};
	readers.add(now);
	now();
}

/** Forget all of it, as a new window does. For tests. */
export function resetRouter(): void {
	found.clear();
	focusOf.clear();
	setLast(null);
	changed();
}
