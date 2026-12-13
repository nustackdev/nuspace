// The planes tree, read off the space store: what the sidebar walks.
//
// The sidebar driver ships each open branch as `set_planes {parent, ids}`
// and its rows as nodes, so the tree is a join of the two: every plane some
// branch lists, with that branch's own ids as its children, and the space
// row on top once the top branch landed (`ROOT_ID`, its own parent). A row
// whose inputs did not move keeps its object, and a join that moved nothing
// is the same tree, so a cell's write re-renders no tree reader.

import { getNode } from "@nustackdev/ui-core";
import { useTree } from "@nustackdev/ui-kit";
import { KIND_PLANE, KIND_SPACE, type PlaneTree, ROOT_ID, type TreeRow } from "../sidebar/types";
import { spacePath } from "./store";
import type { SpaceNode } from "./types";

const EMPTY: PlaneTree = {};
const NO_NODES: Record<string, SpaceNode> = {};
const NO_PLANES: Record<string, string[]> = {};

function sameRow(a: TreeRow, b: TreeRow): boolean {
	return (
		a.title === b.title &&
		a.name === b.name &&
		a.parent === b.parent &&
		a.icon === b.icon &&
		a.spec === b.spec &&
		a.system === b.system &&
		a.hidden === b.hidden &&
		a.kind === b.kind &&
		a.children.length === b.children.length &&
		a.children.every((c, i) => c === b.children[i])
	);
}

/** The flat tree of `nodes` and `planes`, keeping every row of `before` that did not move. */
export function joinPlanes(
	nodes: Record<string, SpaceNode>,
	planes: Record<string, string[]>,
	before: PlaneTree = EMPTY,
): PlaneTree {
	const out: PlaneTree = {};
	let moved = false;
	const put = (row: TreeRow) => {
		const was = before[row.id];
		const keep = was && sameRow(was, row);
		out[row.id] = keep ? was : row;
		if (!keep) moved = true;
	};
	if (planes[ROOT_ID]) {
		put({
			id: ROOT_ID,
			kind: KIND_SPACE,
			title: "",
			name: "",
			hidden: false,
			parent: ROOT_ID,
			children: planes[ROOT_ID],
			spec: "",
			icon: "",
			system: false,
		});
	}
	for (const [parent, ids] of Object.entries(planes)) {
		for (const id of ids) {
			const node = nodes[id];
			if (!node || id in out) continue;
			put({
				id,
				kind: KIND_PLANE,
				title: node.title,
				name: node.name || node.title,
				hidden: (node.name || node.title).startsWith("."),
				parent: node.parent || parent,
				children: planes[id] ?? [],
				spec: node.spec,
				icon: node.icon,
				system: node.system,
			});
		}
	}
	if (!moved && Object.keys(before).length === Object.keys(out).length) return before;
	return out;
}

let last: { nodes: unknown; planes: unknown; tree: PlaneTree } = {
	nodes: null,
	planes: null,
	tree: EMPTY,
};

/** The planes tree, joined again only when the nodes or the branches move. */
export function usePlaneTree(): PlaneTree {
	return useTree((s) => {
		const props = getNode(s.root, spacePath())?.props;
		const nodes = (props?.nodes as Record<string, SpaceNode> | undefined) ?? NO_NODES;
		const planes = (props?.planes as Record<string, string[]> | undefined) ?? NO_PLANES;
		if (nodes === last.nodes && planes === last.planes) return last.tree;
		last = { nodes, planes, tree: joinPlanes(nodes, planes, last.tree) };
		return last.tree;
	});
}

/** Whether the top branch landed: an empty tree then is an empty space. */
export function usePlaneTreeLoaded(): boolean {
	return useTree((s) => {
		const planes = getNode(s.root, spacePath())?.props.planes as
			| Record<string, string[]>
			| undefined;
		return planes?.[ROOT_ID] !== undefined;
	});
}
