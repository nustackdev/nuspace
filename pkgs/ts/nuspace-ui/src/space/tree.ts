// The planes tree, read off the space store: what the sidebar walks.
//
// The sidebar driver ships each open branch by change (`tree.insert`,
// `.remove`, `.clear` on `planes/<parent>`, ./store.ts), and the join holds
// the entry and node rows of each plane a branch lists while it follows
// them, so the tree is a join of the two: every plane some branch lists,
// with that branch's own ids as its children, and the space row on top once
// the top branch landed (`ROOT_ID`, its own parent).
//
// The join follows only what it reads: the branches, and the rows of each
// plane a branch holds. A cell's write, or a plane no branch lists, wakes
// nothing here. A wake joins again only the rows it is about, so one
// branch's change never reads another's. A row whose inputs did not move
// keeps its object, and a join that moved nothing is the same tree, so no
// reader re-renders.

import type { Path } from "@nustackdev/ui-core";
import { tree } from "@nustackdev/ui-kit";
import { useSyncExternalStore } from "react";
import { listIds } from "../core/lists";
import { KIND_PLANE, KIND_SPACE, type PlaneTree, ROOT_ID, type TreeRow } from "../sidebar/types";
import { branchPath, planeKey, planeNode, rowPath, watchRow } from "./store";
import type { SpaceNode } from "./types";

const EMPTY: PlaneTree = {};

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
	nodes: (id: string) => SpaceNode | null | undefined,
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
			const node = nodes(id);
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

// -- The live join ---------------------------------------------------------------
//
// One for the tab, kept while anyone reads it: a reader on the branches'
// parent node (which branches there are), one per branch, and one per plane
// a branch holds. Each wake joins again only what it is about: a branch op
// its parent's row and the rows that came or went, a row write that row.

const readers = new Set<() => void>();
let joined: PlaneTree = EMPTY;
let loaded = false;
let offPlanes: (() => void) | null = null;
/** Each branch followed: its ids as last read, and how to stop. */
const followed = new Map<string, { ids: string[]; off: () => void }>();
/** Each listed plane: the branch that lists it, and how to stop hearing and holding its rows. */
const listed = new Map<string, { parent: string; off: () => void }>();

function planesPath(): Path {
	return branchPath("").slice(0, -1);
}

function branchesHeld(): Record<string, string[]> {
	const planes: Record<string, string[]> = {};
	for (const parent of tree.getIn(planesPath())?.children.keys() ?? []) {
		planes[parent] = listIds(branchPath(parent));
	}
	return planes;
}

// Not followed (no reader yet, a first render): read once, follow nothing.
function readOnce(): void {
	const planes = branchesHeld();
	joined = joinPlanes(planeNode, planes, joined);
	loaded = planes[ROOT_ID] !== undefined;
}

/** Row `id` as the branches and its node say now, null for none. */
function rowOf(id: string): TreeRow | null {
	const children = followed.get(id)?.ids ?? [];
	if (id === ROOT_ID) {
		if (!followed.has(ROOT_ID)) return null;
		return {
			id: ROOT_ID,
			kind: KIND_SPACE,
			title: "",
			name: "",
			hidden: false,
			parent: ROOT_ID,
			children,
			spec: "",
			icon: "",
			system: false,
		};
	}
	const parent = listed.get(id)?.parent;
	const node = parent === undefined ? null : planeNode(id);
	if (parent === undefined || !node) return null;
	return {
		id,
		kind: KIND_PLANE,
		title: node.title,
		name: node.name || node.title,
		hidden: (node.name || node.title).startsWith("."),
		parent: node.parent || parent,
		children,
		spec: node.spec,
		icon: node.icon,
		system: node.system,
	};
}

/** Join rows `ids` again, and wake the readers when one moved. */
function rejoin(ids: Iterable<string>): void {
	let next: PlaneTree | null = null;
	for (const id of ids) {
		const row = rowOf(id);
		const was = joined[id];
		if (!row && !was) continue;
		if (row && was && sameRow(was, row)) continue;
		next ??= { ...joined };
		if (row) next[id] = row;
		else delete next[id];
	}
	const nowLoaded = followed.has(ROOT_ID);
	if (!next && nowLoaded === loaded) return;
	if (next) joined = next;
	loaded = nowLoaded;
	for (const wake of [...readers]) wake();
}

/** Hear and hold plane `id`'s node and entry rows. Returns the let go. */
function follow(id: string): () => void {
	const wake = () => rejoin([id]);
	const offs = [
		tree.subscribe(rowPath("nodes", id), wake),
		tree.subscribe(rowPath("entries", planeKey(id)), wake),
		watchRow("nodes", id),
		watchRow("entries", planeKey(id)),
	];
	return () => {
		for (const off of offs) off();
	};
}

/**
 * Branch `parent` as it is now: its rows that came or went, and its own. A
 * branch is there while its node is: one opened empty has no order yet (the
 * server ships it `tree.more` alone), and is followed for its first plane.
 */
function syncBranch(parent: string): void {
	const was = followed.get(parent);
	const ids = tree.getIn(branchPath(parent)) ? listIds(branchPath(parent)) : null;
	const before = was?.ids ?? [];
	if (ids === null) {
		if (was) {
			was.off();
			followed.delete(parent);
		}
	} else if (was) was.ids = ids;
	else
		followed.set(parent, {
			ids,
			off: tree.subscribe(branchPath(parent), () => syncBranch(parent), "children"),
		});
	const now = new Set(ids ?? []);
	const touched = new Set<string>([parent]);
	for (const id of before) {
		if (now.has(id) || listed.get(id)?.parent !== parent) continue;
		listed.get(id)?.off();
		listed.delete(id);
		touched.add(id);
	}
	for (const id of now) {
		const held = listed.get(id);
		if (held?.parent === parent) continue;
		held?.off();
		listed.set(id, { parent, off: follow(id) });
		touched.add(id);
	}
	rejoin(touched);
}

/** The branches there are: follow the new ones, let the closed ones go. */
function syncBranches(): void {
	const there = new Set(tree.getIn(planesPath())?.children.keys() ?? []);
	for (const parent of [...followed.keys()]) if (!there.has(parent)) syncBranch(parent);
	for (const parent of there) if (!followed.has(parent)) syncBranch(parent);
}

function subscribe(wake: () => void): () => void {
	readers.add(wake);
	if (!offPlanes) {
		offPlanes = tree.subscribe(planesPath(), syncBranches, "children");
		joined = EMPTY;
		loaded = false;
		syncBranches();
	}
	return () => {
		readers.delete(wake);
		if (readers.size) return;
		offPlanes?.();
		offPlanes = null;
		for (const { off } of [...followed.values(), ...listed.values()]) off();
		followed.clear();
		listed.clear();
	};
}

function read(): PlaneTree {
	if (!offPlanes) readOnce();
	return joined;
}

/** The planes tree, joined again only when a branch or a listed plane's row moves. */
export function usePlaneTree(): PlaneTree {
	return useSyncExternalStore(subscribe, read, read);
}

/** Whether the top branch landed: an empty tree then is an empty space. */
export function usePlaneTreeLoaded(): boolean {
	const get = () => {
		if (!offPlanes) readOnce();
		return loaded;
	};
	return useSyncExternalStore(subscribe, get, get);
}
