// The space store: the browser's one picture of the space, under the
// SpaceRef node. Mirrors `nuspace/web/refs/space.py`.
//
// Shaped like the space and nothing else, one tree node per fact, so a write
// about one id wakes the readers of that id and nobody else:
//
//   <space>/nodes/<id>            props.node: the node's row
//   <space>/status/<slot>/<id>    props.status: a shown id's state in one slot's run
//   <space>/gone/<slot>/<id>      there: the id left what slot `slot` shows
//   <space>/planes/<parent>       a parent's child planes, a keyed order (../core/lists.ts),
//                                 props.more: whether the branch holds more
//
// Many writers feed it (the slot driver its plane and trail, a CellFrame's
// driver the cell it shows, the sidebar driver its open branches) and every
// write is keyed, so none collides with another.
//
//   set_nodes                      upsert: a node whose fields did not move writes nothing
//   drop_nodes                     gone: removed, or no longer sent to anyone here
//   tree.insert / .remove / .clear a branch's child planes, by change
//   tree.more                      whether a branch holds child planes past its window
//   set_status                     a shown id's state in one slot's run
//   answer                         the answer to an `info` or `targets` ask, by its token
//
// Each lands as its own op, or as a `write` whose payload names the op.
//
// What a frame needs lives as long as some frame shows it (../cellframe/
// shown.ts): its status and its gone mark go with the slot's hide, a cell's
// row with the last hide anywhere, unless something keeps it (`keepRow`). A
// status for an id no frame in that slot shows is not kept, nor a cell's row
// no frame shows and nothing keeps. A branch goes with
// its clear. Plane rows stay: the sidebar, a trail and the desks read
// them from writers that do not send them again, bounded by the planes this
// tab has listed. The tree is erased on a reconnect, and the store with it.

import { type NodeHandler, OP_ERROR, type Path, type Props } from "@nustackdev/ui-core";
import { type NodeEntry, nodeAt, shallowEqual, tree, useNodeSelect } from "@nustackdev/ui-kit";
import { useCallback, useMemo, useRef, useSyncExternalStore } from "react";
import { applyListAt, ensureNode, useListIds } from "../core/lists";
import type { CellStatus } from "../plane/base/types";
import { coerceNode, coerceState, type SpaceNode, sameNode } from "./types";

/** Where the SpaceRef node sits when nothing has said otherwise. */
export const SPACE: Path = ["space"];

let at: Path = SPACE;

/** Where the SpaceRef node is: where its last write landed. */
export function spacePath(): Path {
	return at;
}

const NODES = "nodes";
const STATUS = "status";
const GONE = "gone";
const PLANES = "planes";

/** Where node `id`'s row is kept. */
export function nodePath(id: string): Path {
	return [...at, NODES, id];
}

/** Where `id`'s status in slot `slot`'s run is kept. */
export function statusPath(slot: string, id: string): Path {
	return [...at, STATUS, slot, id];
}

function gonePath(slot: string, id: string): Path {
	return [...at, GONE, slot, id];
}

/** Where `parent`'s child planes are kept: a keyed order. */
export function branchPath(parent: string): Path {
	return [...at, PLANES, parent];
}

// -- What frames show ---------------------------------------------------------
//
// Which slots hold each id shown, kept by ../cellframe/shown.ts: counted now
// or shown to the server and not hidden yet. A drop marks the id gone in each
// of them, and a status lands only for a slot that holds the id.

const showing = new Map<string, Set<string>>();

/** Whether slot `slot` holds `id` shown. */
export function holdsShown(slot: string, id: string): boolean {
	return showing.get(id)?.has(slot) ?? false;
}

/** Slot `slot` starts holding `id` shown. */
export function holdShown(slot: string, id: string): void {
	let slots = showing.get(id);
	if (!slots) {
		slots = new Set();
		showing.set(id, slots);
	}
	slots.add(slot);
}

/**
 * Slot `slot` let `id` go: its status and gone mark there go too, and a
 * cell's row once no slot holds it and nothing keeps it (the next show
 * ships it again).
 */
export function releaseShown(slot: string, id: string): void {
	const slots = showing.get(id);
	slots?.delete(slot);
	tree.batch(() => {
		if (nodeAt(statusPath(slot, id))) tree.remove(statusPath(slot, id));
		if (nodeAt(gonePath(slot, id))) tree.remove(gonePath(slot, id));
		if (slots?.size) return;
		showing.delete(id);
		if (!keeping.has(id)) dropCellRow(id);
	});
}

// -- What is kept past its hide -----------------------------------------------
//
// A windowed list unmounts the frames it scrolls past, which hides them from
// the server, which stops feeding them. The list keeps their last rows here
// instead, so a cell scrolled back draws at once while its show goes out
// again. The row is the last one sent: nothing feeds it while it is hidden.
// Keeping a row asks the server for nothing.

/** How many keepers hold each id's row. */
const keeping = new Map<string, number>();

/**
 * Keep cell `id`'s last row while no frame shows it. Counted: the row goes
 * with the last keeper's release once no slot holds it either. Returns the
 * release, which acts once.
 */
export function keepRow(id: string): () => void {
	keeping.set(id, (keeping.get(id) ?? 0) + 1);
	let released = false;
	return () => {
		if (released) return;
		released = true;
		const n = (keeping.get(id) ?? 0) - 1;
		if (n > 0) {
			keeping.set(id, n);
			return;
		}
		keeping.delete(id);
		if (!showing.has(id)) dropCellRow(id);
	};
}

/** `id`'s row goes when it is a cell's: plane rows stay. */
function dropCellRow(id: string): void {
	if (spaceNode(id)?.kind === "cell") tree.remove(nodePath(id));
}

/** Slot `slot` closed: everything kept for it goes. */
export function releaseSlot(slot: string): void {
	for (const [id, slots] of showing) if (slots.has(slot)) releaseShown(slot, id);
	tree.batch(() => {
		for (const kind of [STATUS, GONE]) {
			const path = [...at, kind, slot];
			if (nodeAt(path)) tree.remove(path);
		}
	});
}

// -- The handlers -------------------------------------------------------------

function record(raw: unknown): Record<string, unknown> {
	return raw && typeof raw === "object" && !Array.isArray(raw)
		? (raw as Record<string, unknown>)
		: {};
}

function strs(raw: unknown): string[] {
	return Array.isArray(raw) ? raw.map(String).filter(Boolean) : [];
}

function setNodes(payload: Record<string, unknown>): void {
	for (const raw of Array.isArray(payload.nodes) ? payload.nodes : []) {
		const node = coerceNode(raw);
		if (!node) continue;
		// A cell's row lives while a frame shows it or something keeps it:
		// one landing after its hide (a late frame driver's output) is not
		// kept otherwise.
		if (node.kind === "cell" && !showing.has(node.id) && !keeping.has(node.id)) continue;
		const was = spaceNode(node.id);
		// A node sent without its source keeps the one held: a sidebar row
		// never wipes what a frame was sent.
		if (was && node.source === undefined && was.source !== undefined) {
			node.source = was.source;
			node.draws = was.draws;
		}
		// Only a frame's own row (it carries the source) brings a gone id
		// back: a plane row from the sidebar or a trail never revives a
		// frame its slot's driver dropped.
		if (node.source !== undefined) {
			for (const slot of showing.get(node.id) ?? []) {
				if (nodeAt(gonePath(slot, node.id))) tree.remove(gonePath(slot, node.id));
			}
		}
		if (was && sameNode(was, node)) continue;
		ensureNode(nodePath(node.id));
		tree.setProps(nodePath(node.id), { node });
	}
}

/** Who hears every id `drop_nodes` names (`onDropped`). */
const dropListeners = new Set<(ids: readonly string[]) => void>();

/**
 * Hear the ids each `drop_nodes` names, as it lands: also one no slot holds
 * shown any more (a List cell its window let go before its drop came), which
 * gets no gone mark. Returns the unsubscribe.
 */
export function onDropped(cb: (ids: readonly string[]) => void): () => void {
	dropListeners.add(cb);
	return () => dropListeners.delete(cb);
}

function dropNodes(payload: Record<string, unknown>): void {
	const ids = strs(payload.ids);
	for (const id of ids) {
		if (nodeAt(nodePath(id))) tree.remove(nodePath(id));
		for (const slot of showing.get(id) ?? []) ensureNode(gonePath(slot, id));
	}
	if (ids.length) for (const cb of dropListeners) cb(ids);
}

function setStatus(payload: Record<string, unknown>): void {
	const slot = typeof payload.slot === "string" ? payload.slot : "";
	const id = typeof payload.id === "string" ? payload.id : "";
	if (!slot || !id || !holdsShown(slot, id)) return;
	const status = coerceState(id, payload);
	const path = statusPath(slot, id);
	const was = nodeAt(path)?.props.status as CellStatus | undefined;
	if (was && was.state === status.state && was.error === status.error) return;
	ensureNode(path);
	tree.setProps(path, { status });
}

/** Apply one op to the space store at `path`. Returns why it cannot apply, or null. */
export function applySpaceOp(path: Path, op: string, payload: unknown): string | null {
	at = path;
	const p = record(payload);
	if (op === "set_nodes") setNodes(p);
	else if (op === "drop_nodes") dropNodes(p);
	else if (op === "set_status") setStatus(p);
	else if (op === "answer") answered(typeof p.token === "string" ? p.token : "", p.value);
	else if (op.startsWith("tree.")) {
		const parent = typeof p.parent === "string" ? p.parent : "";
		if (!parent) return null;
		if (op === "tree.more") {
			ensureNode(branchPath(parent));
			tree.setProps(branchPath(parent), { more: p.more === true });
			return null;
		}
		// A clear empties the branch: its node goes, order and `more` both.
		// A follower starting sends its inserts and `more` next, which bring
		// it back; a branch that closed stays gone.
		if (op === "tree.clear") {
			if (nodeAt(branchPath(parent))) tree.remove(branchPath(parent));
			return null;
		}
		return applyListAt(branchPath(parent), op.slice("tree.".length), p);
	}
	return null;
}

/** The ops the node takes, each bound to `applySpaceOp`. */
const OPS = [
	"set_nodes",
	"drop_nodes",
	"tree.insert",
	"tree.remove",
	"tree.clear",
	"tree.more",
	"set_status",
	"answer",
] as const;

function handler(named?: string): NodeHandler {
	return (ctx, payload) => {
		const op = named ?? String(record(payload).op ?? "");
		const why = applySpaceOp(ctx.path, op, payload);
		if (!why) return;
		ctx.store.send({
			op: OP_ERROR,
			ref: ctx.path,
			payload: { code: "payload_invalid", message: `${op}: ${why}` },
			id: ctx.frame.id,
		});
	};
}

/** The SpaceRef node: draws nothing, holds the space store. */
export const SpaceRef: NodeEntry = {
	component: () => null,
	handlers: {
		...Object.fromEntries(OPS.map((op) => [op, handler(op)])),
		// The same ops as one `write`, the payload naming which.
		write: handler(),
	},
	// Erased (a reconnect): every ask still waiting hears nothing back.
	dispose: () => {
		const then = [...waiting.values()];
		waiting.clear();
		for (const fn of then) fn(undefined);
	},
};

// -- Answers ------------------------------------------------------------------

const waiting = new Map<string, (value: unknown) => void>();

/** Call `then` once with the answer to `token`, `undefined` when the session ends first. */
export function onAnswer(token: string, then: (value: unknown) => void): void {
	waiting.set(token, then);
}

/** Stop waiting on `token`: the asker went. */
export function dropAnswer(token: string): void {
	waiting.delete(token);
}

function answered(token: string, value: unknown): void {
	const then = waiting.get(token);
	waiting.delete(token);
	then?.(value);
}

// -- Reads --------------------------------------------------------------------

const nodeOf = (n: { props: Props } | null) => (n?.props.node as SpaceNode | undefined) ?? null;

/** The node `id`, outside render. Null while none landed. */
export function spaceNode(id: string): SpaceNode | null {
	return nodeOf(nodeAt(nodePath(id)));
}

const NOWHERE: Path = ["\0"];

/** The node `id`. Null while none landed, or once it went. Re-renders only when it changes. */
export function useSpaceNode(id: string | null | undefined): SpaceNode | null {
	return useNodeSelect(id ? nodePath(id) : NOWHERE, nodeOf);
}

/** Whether node `id` left what slot `slot` shows: dropped by its frame's driver since it landed. */
export function useSpaceGone(slot: string, id: string): boolean {
	return useNodeSelect(gonePath(slot, id), (n) => n !== null);
}

/** The status of `id` in slot `slot`'s run. Null until one lands. */
export function useSpaceStatus(slot: string, id: string): CellStatus | null {
	return useNodeSelect(
		statusPath(slot, id),
		(n) => (n?.props.status as CellStatus | undefined) ?? null,
	);
}

/** The status of `id` in slot `slot`'s run, outside render. */
export function spaceStatus(slot: string, id: string): CellStatus | null {
	return (nodeAt(statusPath(slot, id))?.props.status as CellStatus | undefined) ?? null;
}

/** The ids slot `slot` holds as gone, outside render. */
export function goneIn(slot: string): string[] {
	return [...(nodeAt([...at, GONE, slot])?.children.keys() ?? [])];
}

/** The ids slot `slot` holds as gone, re-read when one comes or goes. */
export function useGoneIn(slot: string): string[] {
	return useNodeSelect(
		[...at, GONE, slot],
		(n) => (n ? [...n.children.keys()] : NO_IDS),
		"children",
		shallowEqual,
	);
}

const NO_IDS: string[] = [];

/**
 * The node of each of `ids`, in order, null for one not landed: a bounded
 * list (a trail, a desk's planes). Each id's node is read apart, so a write
 * wakes this reader only when it is about one of `ids`.
 */
export function useSpaceNodesOf(ids: readonly string[]): (SpaceNode | null)[] {
	const key = ids.join("\0");
	const last = useRef<(SpaceNode | null)[]>(NO_NODES);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the ids are compared by value.
	const subscribe = useCallback(
		(wake: () => void) => {
			const offs = ids.map((id) => tree.subscribe(nodePath(id), wake));
			return () => {
				for (const off of offs) off();
			};
		},
		[key],
	);
	const read = () => {
		const next = ids.map(spaceNode);
		if (shallowEqual(next, last.current)) return last.current;
		last.current = next;
		return next;
	};
	return useSyncExternalStore(subscribe, read, read);
}

const NO_NODES: (SpaceNode | null)[] = [];

/** The title and icon of each of `ids`, in order: a header's trail. An id not landed reads empty. */
export function useSpaceLooks(
	ids: readonly string[],
): { id: string; title: string; icon: string }[] {
	const nodes = useSpaceNodesOf(ids);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the nodes are read off the ids, in order.
	return useMemo(
		() =>
			nodes.map((node, i) => ({ id: ids[i], title: node?.title ?? "", icon: node?.icon ?? "" })),
		[nodes],
	);
}

/** Every child plane `parent`'s branch holds, in order. Re-renders when that branch moves. */
export function useBranch(parent: string): string[] {
	return useListIds(branchPath(parent));
}

/** Whether `parent`'s branch holds child planes past what it shows. */
export function useBranchMore(parent: string): boolean {
	return useNodeSelect(branchPath(parent), (n) => n?.props.more === true);
}

// -- Optimistic patches -------------------------------------------------------

/** Merge `fields` into node `id`, locally: a rename or an icon moves at once, the next `set_nodes` confirms. */
export function patchSpaceNode(id: string, fields: Partial<SpaceNode>): void {
	const node = spaceNode(id);
	if (!node) return;
	tree.setProps(nodePath(id), { node: { ...node, ...fields } });
}
