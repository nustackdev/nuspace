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
//   /                            what this window showed last, else what the
//                                server says: the first Page
//
// Anything else is missing, and says so where it is. What the server has
// answered is kept, so Back and a link to a path don't ask again.
//
// The two that speak with the server, ./address.ts and ./openList.ts, are apart
// from this: nothing here sends anything.

import {
	type AnchorRule,
	defaultAnchorRule,
	type Entry,
	History,
	parseQuery,
} from "@nustackdev/ui-kit";
import { useSyncExternalStore } from "react";
import { type Link, type Params, withQuery } from "./wire";

/** What the stage shows. */
export type Route =
	/** The server has not said yet which Cell the address names. */
	| { kind: "pending" }
	/** The address names none. "/" is that of a space with no Pages. */
	| { kind: "missing"; address: string }
	/** One Cell, which fills it. */
	| { kind: "solo"; cell: string; params: Params };

/** What a pathname names. `address` is spelled one way, whatever way it came. */
export type Shape =
	| { kind: "root"; address: "/" }
	| { kind: "cell"; cell: string }
	| { kind: "path"; address: string }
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
	if (parts[0] !== "c" || parts.includes(null)) return { kind: "none" };
	const names = parts.slice(1) as string[];
	if (names.length === 1 && /^@./.test(names[0])) return { kind: "cell", cell: names[0].slice(1) };
	return { kind: "path", address: pathHref(names) };
}

/** The address of a Cell by its path: its names from the top, none for the root. */
export function pathHref(names: readonly string[]): string {
	return `/c/${names.map(encodeURIComponent).join("/")}`;
}

// -- What it knows --------------------------------------------------------------

/** By address, the Cell the server says it names, "" for none. */
const found = new Map<string, string>();

const LAST = "nuspace.last";

/** What the stage showed last in this window, also after a reload. */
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

/** What the stage shows at `entry`. */
export function resolve({ path, query }: Pick<Entry, "path" | "query">): Route {
	const shape = shapeOf(path);
	switch (shape.kind) {
		case "cell":
			return { kind: "solo", cell: shape.cell, params: query };
		case "path":
			return byAddress(shape.address, query);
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

/** The Cell you are on, "" for none. */
export function focusedCell(): string {
	const route = currentRoute();
	return route.kind === "solo" ? route.cell : "";
}

/** The params `cell` shows with, none when it doesn't show. */
export function paramsOf(cell: string): Params {
	const route = currentRoute();
	return route.kind === "solo" && route.cell === cell ? route.params : {};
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

/** The rule for a click on a link: a move, but for a link to what the stage shows already. */
export const openRule: AnchorRule = (href, gesture, anchor, event) => {
	const { pathname, search, hash } = new URL(href, window.location.origin);
	const to = resolve({ path: pathname, query: parseQuery(search) });
	if (gesture === "plain" && !hash && to.kind === "solo" && same(to, currentRoute())) return true;
	return defaultAnchorRule(href, gesture, anchor, event);
};

/** Forget all of it, as a new window does. For tests. */
export function resetRouter(): void {
	found.clear();
	setLast(null);
	changed();
}
