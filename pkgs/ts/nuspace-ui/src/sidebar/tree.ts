// The Planes tree's rows: the tree flattened into what the fold state shows.
//
// The tree is flattened into the list of currently visible rows before it is
// rendered. Recursion made every cross-row question (what is below me, who is
// my parent, where does the indent guide run) unanswerable, which is why there
// was no keyboard model at all. Off a flat list it is a `role="tree"` with a
// roving tabindex and the usual four arrows.

import {
	ancestorsOf,
	childrenOf,
	KIND_SPACE,
	type PlaneTree,
	ROOT_ID,
	type RowKind,
	type TreeRow,
} from "./types";

/** One visible line of the tree, in render order. */
export type VisibleRow = {
	/** Expansion + focus key. A row id, which is unique space-wide. */
	key: string;
	id: string;
	kind: RowKind;
	depth: number;
	title: string;
	/** The registered Plane it was made from, for its fallback icon. */
	spec: string;
	/** The plane's own `meta.icon`, "" when it has none. */
	icon: string;
	hasKids: boolean;
	open: boolean;
	/** Row key of the parent, or null at the top. */
	parent: string | null;
	/** 1-based position among *siblings*, which is what aria-posinset means. */
	pos: number;
	/** Number of siblings, for aria-setsize. */
	size: number;
};

/**
 * Whether an open row shows the "No planes inside" line under it. Every plane
 * folds and unfolds, leaf or not, the way Notion's pages do; a leaf that is
 * open has nothing to show but that line.
 */
export function showsNoPlanes(row: VisibleRow): boolean {
	return row.open && !row.hasKids;
}

/**
 * A row's children as the tree draws them: a hidden child is left out and its
 * own children take its place, so nothing under it goes missing.
 */
export function shownChildren(tree: PlaneTree, id: string, hidden: ReadonlySet<string>): TreeRow[] {
	const out: TreeRow[] = [];
	for (const kid of childrenOf(tree, id)) {
		if (hidden.has(kid.id)) out.push(...shownChildren(tree, kid.id, hidden));
		else out.push(kid);
	}
	return out;
}

/** Walk the tree into the flat list of rows the current fold state shows. */
function flatten(
	tree: PlaneTree,
	id: string,
	depth: number,
	parent: string | null,
	pos: number,
	size: number,
	expanded: Set<string>,
	hidden: ReadonlySet<string>,
	out: VisibleRow[],
): void {
	const row = tree[id];
	if (!row) return;
	const kids = shownChildren(tree, id, hidden);
	const open = expanded.has(id);
	out.push({
		key: id,
		id,
		kind: row.kind,
		depth,
		title: row.title || "Untitled",
		spec: row.spec,
		icon: row.icon,
		hasKids: kids.length > 0,
		open,
		parent,
		pos,
		size,
	});
	if (!open) return;
	kids.forEach((kid, i) => {
		flatten(tree, kid.id, depth + 1, id, i + 1, kids.length, expanded, hidden, out);
	});
}

/**
 * Every visible row under `top`, the root's children: the root is walked
 * through rather than drawn, since the Planes section title stands in for it.
 * `hidden` rows are drawn elsewhere (the role planes, ./nav.ts), so the tree
 * skips them and draws their children in their place.
 */
export function visibleRows(
	tree: PlaneTree,
	top: { id: string }[],
	expanded: Set<string>,
	hidden: ReadonlySet<string> = new Set(),
): VisibleRow[] {
	const shown = top.flatMap((row) =>
		hidden.has(row.id) ? shownChildren(tree, row.id, hidden) : [row],
	);
	const out: VisibleRow[] = [];
	shown.forEach((row, i) => {
		flatten(tree, row.id, 0, null, i + 1, shown.length, expanded, hidden, out);
	});
	return out;
}

/** A branch whose shown rows end at a row: its parent plane, and the depth its rows sit at. */
export type BranchEnd = { parent: string; depth: number };

/**
 * The branches whose shown rows end at each row, innermost first, by row
 * key: where a branch's "more" line goes. A branch is its rows' plane parent
 * in the tree, so the children of a hidden role plane, drawn at the top,
 * are their own branch, never the root's.
 */
export function branchEnds(tree: PlaneTree, rows: readonly VisibleRow[]): Map<string, BranchEnd[]> {
	const byKey = new Map(rows.map((r) => [r.key, r]));
	const branch = (r: VisibleRow) => tree[r.id]?.parent ?? ROOT_ID;
	const out = new Map<string, BranchEnd[]>();
	rows.forEach((row, i) => {
		const next = rows[i + 1];
		const ends: BranchEnd[] = [];
		let at: VisibleRow | undefined = row;
		while (at) {
			// The next row is inside this one, or a sibling in its branch: nothing ends.
			if (next && next.depth > at.depth) break;
			if (next && next.depth === at.depth && branch(next) === branch(at)) break;
			ends.push({ parent: branch(at), depth: at.depth });
			// A row at this depth goes on, under the same parent row: nothing above ends.
			if (next && next.depth === at.depth) break;
			at = at.parent === null ? undefined : byKey.get(at.parent);
		}
		if (ends.length) out.set(row.key, ends);
	});
	return out;
}

/** A row and everything under it, which is what a delete takes. */
export function subtreeOf(tree: PlaneTree, id: string): string[] {
	const out = [id];
	for (const kid of childrenOf(tree, id)) out.push(...subtreeOf(tree, kid.id));
	return out;
}

/** The names a plane's siblings hold in their parent, off the tree. */
export function siblingNames(tree: PlaneTree, id: string): string[] {
	const parent = tree[id]?.parent;
	if (parent === undefined) return [];
	return childrenOf(tree, parent)
		.filter((r) => r.id !== id && r.name)
		.map((r) => r.name);
}

/** A plane's path's names from the top, root left out, off the tree: null where the tree lacks a step. */
export function namesOf(tree: PlaneTree, id: string): string[] | null {
	const row = tree[id];
	const chain = ancestorsOf(tree, id);
	// The walk up reaches the space row, or a step is missing.
	if (!row || chain[0]?.kind !== KIND_SPACE) return null;
	const names = [...chain.slice(1).map((r) => r.name), row.name];
	return names.every(Boolean) ? names : null;
}
