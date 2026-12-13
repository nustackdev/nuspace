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
// The browser half is which branches are open. The server hears each open
// and close (`plane.expand`, `plane.collapse`), so it feeds those branches;
// none of it survives a reload, and none of it should. It lives in the
// node's `local` prop (see core/local.ts).

import type { Path, Props } from "@nustackdev/ui-core";
import { useProps } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { useShowDotted } from "../core/dotted";
import { patchLocal, useLocalSlot } from "../core/local";
import { usePlaneTree, usePlaneTreeLoaded } from "../space/tree";
import { coerceRegistered, type PlaneTree, type SidebarValue, withoutDotted } from "./types";

// -- Browser-owned state ------------------------------------------------------

export type SidebarState = {
	/** Rows whose children are showing. A Plane id per entry. */
	expanded: string[];
};

export const EMPTY_LOCAL: SidebarState = { expanded: [] };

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
	return useLocalSlot(path, EMPTY_LOCAL, (s) => s.expanded);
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
	patchLocal(path, EMPTY_LOCAL, patch);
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
