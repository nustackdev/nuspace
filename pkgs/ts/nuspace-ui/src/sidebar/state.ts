// The SidebarRef node: what the wire writes, and the fold state the browser
// keeps.
//
// The planes tree is not here: the sidebar driver feeds it into the space
// store (../space/tree.ts), one open branch at a time, and the sidebar reads
// it there like every other surface naming a plane. What stays on this node
// is the sidebar's own: the registered Planes the Add plane popup offers,
// seeded as the `registered` prop at boot and replaced by `set_registered`
// after a rescan of the specs.
//
// The browser half is which branches are open, and how many pages more each
// was asked. The server hears each open, close and page (`plane.expand`,
// `plane.collapse`, `plane.page`), so it feeds those branches. The folds are
// the tab's, not the session's: they live here, outside the tree, so a
// reconnect (which erases the tree) keeps them, and the sidebar opens each
// again, its pages too, once the new session listens (`useReopenFolds`).
// None of it survives a reload, and none of it should.

import { ANY_EVENT, type Path, type Props } from "@nustackdev/ui-core";
import { useProps } from "@nustackdev/ui-kit";
import { useEffect, useMemo, useRef, useSyncExternalStore } from "react";
import { useShowDotted } from "../core/dotted";
import { useWatched } from "../core/watched";
import { opRef } from "../core/wire";
import { usePlaneTree, usePlaneTreeLoaded } from "../space/tree";
import {
	coerceRegistered,
	type PlaneTree,
	ROOT_ID,
	type SidebarValue,
	withoutDotted,
} from "./types";

// -- Browser-owned state ------------------------------------------------------

export type SidebarState = {
	/** Rows whose children are showing. A Plane id per entry. */
	expanded: string[];
	/** How many pages more each branch was asked (`plane.page`), by plane id, root included. */
	pages: Record<string, number>;
};

export const EMPTY_LOCAL: SidebarState = { expanded: [], pages: {} };

/** The folds, per sidebar path. */
const folds = new Map<string, SidebarState>();
const readers = new Set<() => void>();

function foldsOf(path: Path): SidebarState {
	return folds.get(JSON.stringify(path)) ?? EMPTY_LOCAL;
}

function subscribeFolds(wake: () => void): () => void {
	readers.add(wake);
	return () => readers.delete(wake);
}

// -- The write handler's body -------------------------------------------------

/** Apply one inbound payload to this node's props. Pure, so it is testable. */
export function applySidebarWrite(props: Props, payload: unknown): void {
	const p = (payload ?? {}) as Record<string, unknown>;
	if (p.op === "set_registered") {
		props.registered = Array.isArray(p.registered) ? p.registered : [];
	}
}

// -- Reads --------------------------------------------------------------------

/** The tree off the space store, and the registered Planes off this node. */
export function useSidebarValue(path: Path): SidebarValue {
	const props = useProps(path);
	const tree = usePlaneTree();
	const loaded = usePlaneTreeLoaded();
	const raw = props.registered;
	const registered = useMemo(() => coerceRegistered(raw), [raw]);
	return useMemo(() => ({ tree, loaded, registered }), [tree, loaded, registered]);
}

export { usePlaneTree, usePlaneTreeLoaded };

export function useExpanded(path: Path): string[] {
	const read = () => foldsOf(path).expanded;
	return useSyncExternalStore(subscribeFolds, read, read);
}

/** The folds of the sidebar at `path`, outside render. */
export function foldsNow(path: Path): SidebarState {
	return foldsOf(path);
}

/** Forget every fold. Tests only. */
export function resetFolds(): void {
	folds.clear();
	for (const wake of [...readers]) wake();
}

/**
 * Open every fold this tab holds again on the session the sidebar at `path`
 * mounted in, each with the pages it had: a new session (a reconnect) has
 * heard none of them. Sent once per mount, once the server listens for
 * `plane.page`, through `page`: on a closed branch a page opens it with one
 * page, on an open one it adds one, and one name keeps them in order.
 */
/** The fold key of a package's group in Specs: browser-only, never a plane id. */
export const groupKey = (pkg: string) => `ext:${pkg}`;

/** Whether a fold key is a Specs group's: it stays in the browser, the server never hears it. */
export const isGroupKey = (id: string) => id.startsWith("ext:");

export function useReopenFolds(path: Path, page: (planeId: string) => void): void {
	const key = JSON.stringify(path);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const at = useMemo(() => opRef(path, "plane.page"), [key]);
	const listens = useWatched(at, ANY_EVENT);
	const sent = useRef(false);
	const send = useRef(page);
	send.current = page;
	// biome-ignore lint/correctness/useExhaustiveDependencies: once per mount of the node.
	useEffect(() => {
		if (!listens || sent.current) return;
		sent.current = true;
		const { expanded, pages } = foldsOf(path);
		for (const id of [ROOT_ID, ...expanded.filter((id) => !isGroupKey(id))]) {
			const times = (pages[id] ?? 0) + (id === ROOT_ID ? 0 : 1);
			for (let i = 0; i < times; i++) send.current(id);
		}
	}, [key, listens]);
}

// -- Writes -------------------------------------------------------------------

/**
 * Patch the browser-owned fold state. Module-level rather than a hook so event
 * handlers deep in the tree can call it without prop-drilling, and so it never
 * participates in a render.
 */
export function patchSidebar(
	path: Path,
	patch: Partial<SidebarState> | ((s: SidebarState) => Partial<SidebarState>),
): void {
	const was = foldsOf(path);
	folds.set(JSON.stringify(path), {
		...was,
		...(typeof patch === "function" ? patch(was) : patch),
	});
	for (const wake of [...readers]) wake();
}

/** Open or close fold `id`; a closed one forgets its pages. Tell the server beside it. */
export function foldBranch(path: Path, id: string, open: boolean): void {
	patchSidebar(path, (s) => {
		const expanded = s.expanded.filter((x) => x !== id);
		if (open) expanded.push(id);
		if (open || !(id in s.pages)) return { expanded };
		const { [id]: _, ...pages } = s.pages;
		return { expanded, pages };
	});
}

/** One page more of branch `parent` was asked: kept, so a reconnect asks it again. */
export function notePage(path: Path, parent: string): void {
	patchSidebar(path, (s) => ({ pages: { ...s.pages, [parent]: (s.pages[parent] ?? 0) + 1 } }));
}

/**
 * The tree as the sidebar draws it: dot-named planes left out unless this
 * device shows them (../core/dotted.ts). Lookups by id that must find every
 * plane (a tray item's title, a plane gone) read the fed tree instead.
 */
export function useShownTree(tree: PlaneTree): PlaneTree {
	const show = useShowDotted();
	return useMemo(() => (show ? tree : withoutDotted(tree)), [show, tree]);
}
