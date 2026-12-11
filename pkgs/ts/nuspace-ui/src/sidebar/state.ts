// The SidebarRef node: what the wire writes, and the fold state the browser
// keeps.
//
// The wire half is every Plane the open branches hold, a branch at a time by
// `set_branch` (./types.ts `foldBranch`), joined into one flat `tree`, and the
// registered Planes the Add plane popup offers, seeded as the `registered`
// prop at boot and replaced by `set_registered` after a rescan of the specs,
// and the answer to a row menu's `plane.info` (`set_plane_info`, the plane's
// facts, ../plane/info.ts). All land in props.
//
// The browser half is which branches are open. The server never sees it, none
// of it survives a reload, and none of it should. It lives in the node's
// `local` prop (see core/local.ts).
//
// ## Why this type keeps a write handler
//
// Three ops ride a payload told apart by an `op` key, and the store's default
// write has nothing to dispatch on. The first top level `set_branch` also sets
// `loaded`, which is what tells an empty Space from a tree that has not landed.

import { getNode, type Path, type Props } from "@nustackdev/ui-core";
import { useProps, useTree } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { useShowDotted } from "../core/dotted";
import { patchLocal, useLocalSlot } from "../core/local";
import { coercePlaneInfo } from "../plane/info";
import {
	type Branches,
	coerceRegistered,
	EMPTY_BRANCHES,
	EMPTY_TREE,
	foldBranch,
	joinBranches,
	type PlaneTree,
	ROOT_ID,
	type SidebarValue,
	withoutDotted,
} from "./types";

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
	const op = String(p.op ?? "");
	if (op === "set_plane_info") {
		props.planeInfo = coercePlaneInfo(p.info);
		return;
	}
	if (op === "set_registered") {
		props.registered = Array.isArray(p.registered) ? p.registered : [];
		return;
	}
	if (op !== "set_branch") return;
	const parent = String(p.parent ?? "");
	if (!parent) return;
	const ids = Array.isArray(p.ids) ? p.ids.map(String) : [];
	const kept = foldBranch(
		(props.branches as Branches | undefined) ?? EMPTY_BRANCHES,
		parent,
		ids,
		p.rows,
	);
	props.branches = kept;
	props.tree = joinBranches(kept, (props.tree as PlaneTree | undefined) ?? EMPTY_TREE);
	if (parent === ROOT_ID) props.loaded = true;
}

// -- Reads --------------------------------------------------------------------

export function useSidebarValue(path: Path): SidebarValue {
	const props = useProps(path);
	const tree = (props.tree as SidebarValue["tree"] | undefined) ?? EMPTY_TREE;
	const loaded = props.loaded === true;
	const raw = props.registered;
	const registered = useMemo(() => coerceRegistered(raw), [raw]);
	return useMemo(() => ({ tree, loaded, registered }), [tree, loaded, registered]);
}

/** The sidebar node's tree, by its path: what the rail draws beside it. Empty until it lands. */
export function usePlaneTree(sidebar: Path | null): PlaneTree {
	return useTree((s) => {
		const props = sidebar ? getNode(s.root, sidebar)?.props : undefined;
		return (props?.tree as PlaneTree | undefined) ?? EMPTY_TREE;
	});
}

/** Whether the sidebar node's tree has landed: an empty tree then is an empty Space. */
export function usePlaneTreeLoaded(sidebar: Path | null): boolean {
	return useTree((s) => {
		const props = sidebar ? getNode(s.root, sidebar)?.props : undefined;
		return props?.loaded === true;
	});
}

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
