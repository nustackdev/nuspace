// The space store: the browser's one picture of the space, on the SpaceRef
// node. Mirrors `nuspace/web/refs/space.py`.
//
// Shaped like the space and nothing else: nodes by id, child planes by
// parent, statuses by slot then id, and answers by token. Many writers feed
// it (the slot driver its plane and trail, a CellFrame's driver the cell it
// shows, the sidebar driver its open branches) and every write is keyed, so
// none collides with another. What a slot draws stays in the tree by path
// (../slot/address.ts); this holds what every surface names a node by.
//
//   set_nodes   upsert: a node whose fields did not move keeps its object
//   drop_nodes  gone: removed, or no longer sent to anyone here
//   set_planes  a parent's child planes, in order (the sidebar's tree)
//   set_status  a shown id's state in one slot's run
//   answer      the answer to an `info` or `targets` ask, by its token
//
// Each lands as its own op (`Send`), or as a `write` whose payload names the
// op: both reach the same body, `applySpaceOp`.
//
// Readers select one id each (`useSpaceNode`), so a write about one node
// re-renders no reader of another. The tree is cleared on a reconnect, and
// the store with it: nothing here outlives the session that fed it.

import {
	getNode,
	type NodeHandler,
	type Path,
	type Props,
	type TreeNode,
} from "@nustackdev/ui-core";
import { type NodeEntry, nodeAt, tree, useTree } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import type { CellStatus } from "../plane/types";
import { coerceNode, coerceState, type SpaceNode, sameNode } from "./types";

/** Where the SpaceRef node sits when nothing has said otherwise. */
export const SPACE: Path = ["space"];

let at: Path = SPACE;

/** Where the SpaceRef node is: where its last write landed. */
export function spacePath(): Path {
	return at;
}

type Nodes = Record<string, SpaceNode>;
type Statuses = Record<string, Record<string, CellStatus>>;

const NO_NODES: Nodes = {};
const NO_PLANES: Record<string, string[]> = {};

// -- The handler's body -------------------------------------------------------

function record(raw: unknown): Record<string, unknown> {
	return raw && typeof raw === "object" && !Array.isArray(raw)
		? (raw as Record<string, unknown>)
		: {};
}

function strs(raw: unknown): string[] {
	return Array.isArray(raw) ? raw.map(String).filter(Boolean) : [];
}

/** Apply one op to the space node's props. Pure, so it is testable. */
export function applySpaceOp(props: Props, op: string, payload: unknown): void {
	const p = record(payload);
	if (op === "set_nodes") {
		const kept = (props.nodes as Nodes | undefined) ?? NO_NODES;
		let next: Nodes | null = null;
		let gone = props.gone as Record<string, true> | undefined;
		for (const raw of Array.isArray(p.nodes) ? p.nodes : []) {
			const node = coerceNode(raw);
			if (!node) continue;
			const was = kept[node.id];
			// A node sent without its source keeps the one held: a sidebar
			// row never wipes what a frame was sent.
			if (was && node.source === undefined && was.source !== undefined) {
				node.source = was.source;
				node.draws = was.draws;
			}
			if (gone?.[node.id]) {
				gone = { ...gone };
				delete gone[node.id];
			}
			if (was && sameNode(was, node)) continue;
			next ??= { ...kept };
			next[node.id] = node;
		}
		if (next) props.nodes = next;
		if (gone !== props.gone) props.gone = gone;
		return;
	}
	if (op === "drop_nodes") {
		const ids = strs(p.ids);
		if (!ids.length) return;
		const nodes = { ...((props.nodes as Nodes | undefined) ?? NO_NODES) };
		const gone = { ...((props.gone as Record<string, true> | undefined) ?? {}) };
		for (const id of ids) {
			delete nodes[id];
			gone[id] = true;
		}
		props.nodes = nodes;
		props.gone = gone;
		return;
	}
	if (op === "set_planes") {
		const parent = typeof p.parent === "string" ? p.parent : "";
		if (!parent) return;
		const ids = strs(p.ids);
		const kept = (props.planes as Record<string, string[]> | undefined) ?? NO_PLANES;
		const was = kept[parent];
		if (was && was.length === ids.length && was.every((id, i) => id === ids[i])) return;
		props.planes = { ...kept, [parent]: ids };
		return;
	}
	if (op === "set_status") {
		const slot = typeof p.slot === "string" ? p.slot : "";
		const id = typeof p.id === "string" ? p.id : "";
		if (!slot || !id) return;
		const status = coerceState(id, p);
		const all = (props.status as Statuses | undefined) ?? {};
		const was = all[slot]?.[id];
		if (was && was.state === status.state && was.error === status.error) return;
		props.status = { ...all, [slot]: { ...(all[slot] ?? {}), [id]: status } };
		return;
	}
	if (op === "answer") {
		const token = typeof p.token === "string" ? p.token : "";
		if (!token) return;
		props.answers = { ...((props.answers as Record<string, unknown>) ?? {}), [token]: p.value };
		answered(token, p.value);
	}
}

/** The ops the node takes, each bound to `applySpaceOp`. */
const OPS = ["set_nodes", "drop_nodes", "set_planes", "set_status", "answer"] as const;

function handler(op: string): NodeHandler {
	return (ctx, payload) => {
		at = ctx.path;
		ctx.update((props) => applySpaceOp(props, op, payload));
	};
}

/** The SpaceRef node: draws nothing, holds the space store. */
export const SpaceRef: NodeEntry = {
	component: () => null,
	handlers: {
		...Object.fromEntries(OPS.map((op) => [op, handler(op)])),
		// The same ops as one `write`, the payload naming which.
		write: (ctx, payload) => {
			at = ctx.path;
			const op = String(record(payload).op ?? "");
			ctx.update((props) => applySpaceOp(props, op, payload));
		},
	},
};

// -- Answers ------------------------------------------------------------------

const waiting = new Map<string, (value: unknown) => void>();

/** Call `then` once with the answer to `token`. */
export function onAnswer(token: string, then: (value: unknown) => void): void {
	waiting.set(token, then);
}

function answered(token: string, value: unknown): void {
	const then = waiting.get(token);
	waiting.delete(token);
	then?.(value);
}

// -- Reads --------------------------------------------------------------------

function spaceProps(root: TreeNode): Props | undefined {
	return getNode(root, at)?.props;
}

/** The node `id`, outside render. Null while none landed. */
export function spaceNode(id: string): SpaceNode | null {
	return ((nodeAt(at)?.props.nodes as Nodes | undefined) ?? NO_NODES)[id] ?? null;
}

/** The node `id`. Null while none landed, or once it went. Re-renders only when it changes. */
export function useSpaceNode(id: string | null | undefined): SpaceNode | null {
	return useTree((s) =>
		id ? (((spaceProps(s.root)?.nodes as Nodes | undefined) ?? NO_NODES)[id] ?? null) : null,
	);
}

/** Whether node `id` went: dropped by the server since it landed. */
export function useSpaceGone(id: string): boolean {
	return useTree(
		(s) => (spaceProps(s.root)?.gone as Record<string, true> | undefined)?.[id] === true,
	);
}

/**
 * The title and icon of each of `ids`, in order: a header's trail. Re-renders
 * only when one of them moves; an id not landed reads empty.
 */
export function useSpaceLooks(
	ids: readonly string[],
): { id: string; title: string; icon: string }[] {
	const key = useTree((s) => {
		const nodes = (spaceProps(s.root)?.nodes as Nodes | undefined) ?? NO_NODES;
		return JSON.stringify(ids.map((id) => [id, nodes[id]?.title ?? "", nodes[id]?.icon ?? ""]));
	});
	return useMemo(
		() =>
			(JSON.parse(key) as [string, string, string][]).map(([id, title, icon]) => ({
				id,
				title,
				icon,
			})),
		[key],
	);
}

/** Every node landed, by id. Re-renders on any node's change: for a whole-tree reader. */
export function useSpaceNodes(): Record<string, SpaceNode> {
	return useTree((s) => (spaceProps(s.root)?.nodes as Nodes | undefined) ?? NO_NODES);
}

/** Every parent's child planes, as `set_planes` shipped them. */
export function useSpacePlanes(): Record<string, string[]> {
	return useTree(
		(s) => (spaceProps(s.root)?.planes as Record<string, string[]> | undefined) ?? NO_PLANES,
	);
}

/** The status of `id` in slot `slot`'s run. Null until one lands. */
export function useSpaceStatus(slot: string, id: string): CellStatus | null {
	return useTree((s) => (spaceProps(s.root)?.status as Statuses | undefined)?.[slot]?.[id] ?? null);
}

const NO_STATUS: Record<string, CellStatus> = {};

/** Every status in slot `slot`'s run, by id. Re-renders when any of them moves. */
export function useSpaceStatuses(slot: string): Record<string, CellStatus> {
	return useTree((s) => (spaceProps(s.root)?.status as Statuses | undefined)?.[slot] ?? NO_STATUS);
}

/** The answer to `token`, undefined until it lands (and for no token). */
export function useAnswer(token: string | null): unknown {
	return useTree((s) =>
		token
			? (spaceProps(s.root)?.answers as Record<string, unknown> | undefined)?.[token]
			: undefined,
	);
}

// -- Optimistic patches -------------------------------------------------------

/** Merge `fields` into node `id`, locally: a rename or an icon moves at once, the next `set_nodes` confirms. */
export function patchSpaceNode(id: string, fields: Partial<SpaceNode>): void {
	const node = spaceNode(id);
	if (!node) return;
	const nodes = (nodeAt(at)?.props.nodes as Nodes | undefined) ?? NO_NODES;
	tree.getState().setProps(at, { nodes: { ...nodes, [id]: { ...node, ...fields } } });
}
