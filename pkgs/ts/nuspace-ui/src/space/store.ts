// The space store: the browser's one picture of the space, under the
// SpaceRef node. Mirrors `nuspace/web/refs/space.py`.
//
// The browser is a fabric here: it says which rows it wants and keeps what
// is written down. Shaped like the space and nothing else, one tree node per
// row, so a write about one key wakes the readers of that key and nobody
// else:
//
//   <space>/<table>/<key>      props.row: one row of nodes, sources, entries
//                              or runs (./types.ts); props.gone once dropped
//   <space>/planes/<parent>    a parent's child planes, a keyed order
//                              (../core/lists.ts), props.more: whether the
//                              branch holds more
//
// A row is fed only while something here wants it. Each reader holds its
// key while mounted (`useNode`, `useSource`, `useEntry`, `useRun`), counted
// across the tab: a key going from no users to one, or from one to none,
// goes up as SpaceRef `watch {table, key, on}`, debounced and in order, and
// the server follows it and writes its row. Two users of one key are one
// watch. A key let go takes its row with it, as the watch goes. A new
// session (the server starting to watch `watch` again) heard nothing: every
// held key goes again.
//
//   set_rows {table, rows}         upsert, whole rows: one equal to the held one writes nothing
//   drop_rows {table, keys}        the key's thing is gone: marked gone while held
//   tree.insert / .remove / .clear a branch's child planes, by change
//   tree.more                      whether a branch holds child planes past its window
//   answer                         the answer to an `info` or `targets` ask, by its token
//
// Each lands as its own op, or as a `write` whose payload names the op. The
// tree is erased on a reconnect, and the store with it; the held keys stay
// held, so the new session is told them all.

import { type NodeHandler, OP_ERROR, type Path, type Props } from "@nustackdev/ui-core";
import {
	type CountedKeys,
	countedKeys,
	emitEach,
	isWatched,
	type KeyMove,
	type NodeEntry,
	nodeAt,
	shallowEqual,
	tree,
	useHeldKey,
	useNodeSelect,
} from "@nustackdev/ui-kit";
import { useCallback, useEffect, useMemo, useRef, useSyncExternalStore } from "react";
import { applyListAt, ensureNode, useListIds } from "../core/lists";
import { onWatches } from "../core/watched";
import {
	coerceRow,
	type EntryRow,
	type NodeKind,
	type NodeRow,
	type Row,
	type RowOf,
	type RunRow,
	type SourceRow,
	type SpaceNode,
	sameRow,
	TABLES,
	type Table,
} from "./types";

/** Where the SpaceRef node sits when nothing has said otherwise. */
export const SPACE: Path = ["space"];

let at: Path = SPACE;

/** Where the SpaceRef node is: where its last write landed. */
export function spacePath(): Path {
	return at;
}

const PLANES = "planes";

/** Where row `key` of `table` is kept. */
export function rowPath(table: Table, key: string): Path {
	return [...at, table, key];
}

/** Where `parent`'s child planes are kept: a keyed order. */
export function branchPath(parent: string): Path {
	return [...at, PLANES, parent];
}

// -- Keys ---------------------------------------------------------------------

/** Plane `id`'s permalink: planes form a tree, one place each. */
export function planeKey(id: string): string {
	return `/@${id}`;
}

/** Cell `id`'s permalink in plane `plane`: a leaf cell may sit in several. */
export function cellKey(plane: string, id: string): string {
	return `/@${plane}/@${id}`;
}

/** The permalink of `node`, a `kind` under `parent`. */
export function entryKey(parent: string, node: string, kind: NodeKind): string {
	return kind === "cell" ? cellKey(parent, node) : planeKey(node);
}

/** Between the levels of a run address (`ADDRESS_SEP` in nuspace/web/ops/info.py). */
export const ADDRESS_SEP = " › ";

/**
 * The runs key of what a slot's run `run` runs, its address: the run itself,
 * or the child Run of `cells` under it, one level each (`r7 › a`,
 * `r7 › b › x`). The host resolves it; the row's `id` is the Run's own.
 * "" for no run.
 */
export function runKey(run: string, ...cells: (string | undefined)[]): string {
	if (!run) return "";
	return [run, ...cells.filter((c): c is string => !!c)].join(ADDRESS_SEP);
}

// -- Watches ------------------------------------------------------------------
//
// One counted set for the tab, keyed `<table>\0<key>`. What a flush owes goes
// as one frame of `watch` events while the server listens; a key turning
// off lets its row go at once, told or not.

/** How long watches gather before they go, in ms. */
export const WATCH_DEBOUNCE_MS = 30;

const EVENT = "watch";
const SEP = "\0";

function split(held: string): [Table, string] {
	const i = held.indexOf(SEP);
	return [held.slice(0, i) as Table, held.slice(i + 1)];
}

function sendWatches(moves: KeyMove[]): boolean {
	tree.batch(() => {
		for (const { key, on } of moves) {
			if (on) continue;
			const [table, k] = split(key);
			if (nodeAt(rowPath(table, k))) tree.remove(rowPath(table, k));
		}
	});
	if (!isWatched(at, EVENT)) return false;
	emitEach(
		at,
		EVENT,
		moves.map(({ key, on }) => {
			const [table, k] = split(key);
			return { table, key: k, on };
		}),
	);
	return true;
}

/** The tab's watches, counted per key. */
export const watches: CountedKeys = countedKeys(sendWatches, WATCH_DEBOUNCE_MS);

function heldKey(table: Table, key: string): string {
	return `${table}${SEP}${key}`;
}

/** Hold row `key` of `table` fed until the release. For a reader outside render. */
export function watchRow(table: Table, key: string): () => void {
	return watches.hold(heldKey(table, key));
}

/** Whether anything here holds row `key` of `table`. */
export function watchesRow(table: Table, key: string): boolean {
	return watches.users(heldKey(table, key)) > 0;
}

// The server starting to watch `watch` (a first session, or a reconnect's
// new one) has heard nothing yet: every held key goes again. Any other
// watch change retries what a flush could not send.
let listening = false;
function heard(): void {
	const now = isWatched(at, EVENT);
	if (now && !listening) watches.resend();
	else if (now) watches.flush();
	listening = now;
}
onWatches(heard);

// -- The handlers -------------------------------------------------------------

function samePath(a: Path, b: Path): boolean {
	return a.length === b.length && a.every((seg, i) => seg === b[i]);
}

function record(raw: unknown): Record<string, unknown> {
	return raw && typeof raw === "object" && !Array.isArray(raw)
		? (raw as Record<string, unknown>)
		: {};
}

function tableOf(raw: unknown): Table | null {
	return TABLES.includes(raw as Table) ? (raw as Table) : null;
}

/** Who hears every key `drop_rows` names, and every entry set removed (`onDropped`). */
const dropListeners = new Set<(table: Table, keys: readonly string[]) => void>();

/**
 * Hear the keys of each `drop_rows` as it lands, and of each entry that lands
 * removed: whatever they named left. Returns the unsubscribe.
 */
export function onDropped(cb: (table: Table, keys: readonly string[]) => void): () => void {
	dropListeners.add(cb);
	return () => dropListeners.delete(cb);
}

function setRows(table: Table, payload: Record<string, unknown>): void {
	const removed: string[] = [];
	for (const [key, raw] of Object.entries(record(payload.rows))) {
		const row = coerceRow(table, key, raw);
		if (!row) continue;
		if (table === "entries" && (row as EntryRow).removed) removed.push(key);
		const path = rowPath(table, key);
		const was = nodeAt(path)?.props;
		if (was?.row && !was.gone && sameRow(was.row as Row, row)) continue;
		ensureNode(path);
		tree.setProps(path, { row, gone: false });
	}
	if (removed.length) for (const cb of dropListeners) cb(table, removed);
}

function dropRows(table: Table, payload: Record<string, unknown>): void {
	const keys = Array.isArray(payload.keys) ? payload.keys.map(String).filter(Boolean) : [];
	for (const key of keys) {
		const path = rowPath(table, key);
		// Held, it says gone until let go; not held, nothing is kept.
		if (watchesRow(table, key)) {
			ensureNode(path);
			tree.setProps(path, { row: undefined, gone: true });
		} else if (nodeAt(path)) tree.remove(path);
	}
	if (keys.length) for (const cb of dropListeners) cb(table, keys);
}

/** Apply one op to the space store at `path`. Returns why it cannot apply, or null. */
export function applySpaceOp(path: Path, op: string, payload: unknown): string | null {
	// The node turned up somewhere new: whether the server listens there is
	// read again, so a watch heard before its first write is not lost.
	if (!samePath(path, at)) {
		at = path;
		heard();
	}
	const p = record(payload);
	if (op === "set_rows" || op === "drop_rows") {
		const table = tableOf(p.table);
		if (!table) return `no table ${String(p.table)}`;
		if (op === "set_rows") setRows(table, p);
		else dropRows(table, p);
	} else if (op === "answer") answered(typeof p.token === "string" ? p.token : "", p.value);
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
	"set_rows",
	"drop_rows",
	"tree.insert",
	"tree.remove",
	"tree.clear",
	"tree.more",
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
//
// `read*` and `useRow` read what is held and ask for nothing: a reader that
// draws a row holds it through the `use*` hooks below.

const NOWHERE: Path = ["\0"];

const rowOfNode = (n: { props: Props } | null) => (n?.props.row as Row | undefined) ?? null;

/** Row `key` of `table`, outside render. Null while none landed. */
export function readRow<T extends Table>(table: T, key: string): RowOf[T] | null {
	return key ? (rowOfNode(nodeAt(rowPath(table, key))) as RowOf[T] | null) : null;
}

/** Row `key` of `table`, asking for nothing. Re-renders only when it changes. */
export function useRow<T extends Table>(table: T, key: string | null | undefined): RowOf[T] | null {
	return useNodeSelect(key ? rowPath(table, key) : NOWHERE, rowOfNode) as RowOf[T] | null;
}

/** Whether row `key` of `table` was dropped since it was held: its thing is gone. */
export function useRowGone(table: Table, key: string | null | undefined): boolean {
	return useNodeSelect(key ? rowPath(table, key) : NOWHERE, (n) => n?.props.gone === true);
}

/** Hold row `key` of `table` fed while the caller is mounted and the key is not null. */
export function useHoldRow(table: Table, key: string | null | undefined): void {
	useHeldKey(watches, key ? heldKey(table, key) : null);
}

function useWatched<T extends Table>(table: T, key: string | null | undefined): RowOf[T] | null {
	useHoldRow(table, key);
	return useRow(table, key);
}

/** Node `id`, fed while the caller is mounted. */
export function useNode(id: string | null | undefined): NodeRow | null {
	return useWatched("nodes", id);
}

/** Node `id`'s source, fed while the caller is mounted: an editor's. */
export function useSource(id: string | null | undefined): SourceRow | null {
	return useWatched("sources", id);
}

/** Entry `key` (a permalink, `planeKey` / `cellKey`), fed while the caller is mounted. */
export function useEntry(key: string | null | undefined): EntryRow | null {
	return useWatched("entries", key);
}

/** Run `key` (`runKey`), fed while the caller is mounted. */
export function useRun(key: string | null | undefined): RunRow | null {
	return useWatched("runs", key);
}

// -- A node in its place ------------------------------------------------------
//
// One node row and one entry row joined, the same object while neither
// moves, so a reader keyed on it re-renders only when either does. Null until
// the entry lands: the name is what every reader of a place draws first.

const joined = new WeakMap<EntryRow, { node: NodeRow | null; out: SpaceNode }>();

function join(id: string, kind: NodeKind, node: NodeRow | null, entry: EntryRow | null) {
	if (!entry) return null;
	const was = joined.get(entry);
	if (was && was.node === node && was.out.id === id) return was.out;
	const out: SpaceNode = {
		id,
		kind: node?.kind ?? kind,
		name: entry.name,
		title: entry.name,
		icon: node?.icon ?? "",
		classes: node?.classes ?? NO_CLASSES,
		system: node?.system ?? false,
		parent: entry.parent,
		spec: node?.spec ?? "",
		draws: node?.draws ?? null,
		path: entry.path,
		removed: entry.removed,
	};
	joined.set(entry, { node, out });
	return out;
}

const NO_CLASSES: string[] = [];

/** Plane `id` in its place, outside render, asking for nothing. Null while its entry has not landed. */
export function planeNode(id: string): SpaceNode | null {
	return join(id, "plane", readRow("nodes", id), readRow("entries", planeKey(id)));
}

/** Plane `id` in its place, its node and entry fed while the caller is mounted. */
export function usePlaneNode(id: string | null | undefined): SpaceNode | null {
	const node = useNode(id);
	const entry = useEntry(id ? planeKey(id) : null);
	return id ? join(id, "plane", node, entry) : null;
}

const NO_NODES: (SpaceNode | null)[] = [];

/**
 * Each of planes `ids` in its place, in order, null for one not landed: a
 * bounded list (a trail, a desk's planes). Each id's rows are held and read
 * apart, so a write wakes this reader only when it is about one of `ids`.
 */
export function usePlaneNodes(ids: readonly string[]): (SpaceNode | null)[] {
	const key = ids.join(SEP);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the ids are compared by value.
	useEffect(() => {
		const offs = ids.flatMap((id) => [watchRow("nodes", id), watchRow("entries", planeKey(id))]);
		return () => {
			for (const off of offs) off();
		};
	}, [key]);
	const last = useRef<(SpaceNode | null)[]>(NO_NODES);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the ids are compared by value.
	const subscribe = useCallback(
		(wake: () => void) => {
			const offs = ids.flatMap((id) => [
				tree.subscribe(rowPath("nodes", id), wake),
				tree.subscribe(rowPath("entries", planeKey(id)), wake),
			]);
			return () => {
				for (const off of offs) off();
			};
		},
		[key],
	);
	const read = () => {
		const next = ids.map(planeNode);
		if (shallowEqual(next, last.current)) return last.current;
		last.current = next;
		return next;
	};
	return useSyncExternalStore(subscribe, read, read);
}

/** The title and icon of each of planes `ids`, in order: a header's trail. One not landed reads empty. */
export function useSpaceLooks(
	ids: readonly string[],
): { id: string; title: string; icon: string }[] {
	const nodes = usePlaneNodes(ids);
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

/** Merge `fields` into row `key` of `table`, locally: the change shows at once, the next `set_rows` confirms. */
export function patchRow<T extends Table>(table: T, key: string, fields: Partial<RowOf[T]>): void {
	const row = readRow(table, key);
	if (!row) return;
	tree.setProps(rowPath(table, key), { row: { ...row, ...fields } });
}
