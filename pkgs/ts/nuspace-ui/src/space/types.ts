// What the space store holds, and the wire coercion for it. Mirrors
// `nuspace/web/refs/space.py` `SpaceRef`.
//
// Four tables, each keyed by what it describes (../../task contract):
//
//   nodes     node id     what the node is: kind, classes, icon, spec, system, draws
//   sources   node id     its prog's source, apart, so only an editor pays for it
//   entries   permalink   a node in a place: its name there, its parent, its named path
//   runs      run id      one run: what it runs, where, its state and error
//
// A plane's permalink is `/@<plane>` (planes form a tree, one place each); a
// leaf cell's is `/@<plane>/@<cell>` (it may sit in several planes). Most
// readers want a node in its place, its look and its name together: that is
// `SpaceNode`, joined off one node row and one entry row (./store.ts).
// msgpack payloads arrive untyped, so every field is narrowed here and
// nowhere else.

import type { CellState, CellStatus } from "../plane/base/types";

/** What a node is: a plane, a cell, or the space row the sidebar roots on. */
export type NodeKind = "plane" | "cell" | "space";

const KINDS: readonly string[] = ["plane", "cell", "space"];

/** The tables the store keeps, each at `<space>/<table>/<key>`. */
export type Table = "nodes" | "sources" | "entries" | "runs";

export const TABLES: readonly Table[] = ["nodes", "sources", "entries", "runs"];

/** One node, as `nodes` ships it. */
export type NodeRow = {
	id: string;
	kind: NodeKind;
	/** The protocols it keeps: `web` makes a plane draw itself. */
	classes: string[];
	/** A stored icon spelling (../icon/parse.ts), "" for its gricon. */
	icon: string;
	/** The registered spec it was made from, "" for none. The sidebar's icon fallback. */
	spec: string;
	/** Protected: no delete, no transfer. */
	system: boolean;
	/** Whether its prog draws. Null when the server never said. */
	draws: boolean | null;
};

/** One node's source, as `sources` ships it. */
export type SourceRow = { id: string; source: string };

/** One node in one place, as `entries` ships it. */
export type EntryRow = {
	/** Its permalink: `/@<plane>`, or `/@<plane>/@<cell>`. */
	key: string;
	node: string;
	/** The plane it sits in, `space` at the top. */
	parent: string;
	/** Its name in its parent: required, unique among its siblings. */
	name: string;
	/** Its named path, `/home/growth/roadmap`. */
	path: string;
	/** Removed from its parent, restorable. */
	removed: boolean;
};

/** One run, as `runs` ships it. */
export type RunRow = {
	id: string;
	node: string;
	entry: string;
	state: CellState;
	/** Why it failed, "" for nothing. */
	error: string;
	/** Epoch seconds, null for not yet. */
	started: number | null;
	ended: number | null;
};

export type Row = NodeRow | SourceRow | EntryRow | RunRow;

/** What each table holds. */
export type RowOf = { nodes: NodeRow; sources: SourceRow; entries: EntryRow; runs: RunRow };

/**
 * A node in its place: its entry's name and parent beside its node's look.
 * What a sidebar row, a header, a card or a tab names a plane or a cell by.
 */
export type SpaceNode = {
	id: string;
	kind: NodeKind;
	/** Its name in its parent: required, unique among its siblings. */
	name: string;
	/** What it is shown as: its name. */
	title: string;
	icon: string;
	classes: string[];
	system: boolean;
	/** The plane it sits in, "" for none known. */
	parent: string;
	spec: string;
	draws: boolean | null;
	/** Its named path, "" while its entry has not landed. */
	path: string;
	removed: boolean;
};

function str(r: Record<string, unknown>, k: string): string {
	return typeof r[k] === "string" ? (r[k] as string) : "";
}

function num(r: Record<string, unknown>, k: string): number | null {
	return typeof r[k] === "number" ? (r[k] as number) : null;
}

/** The states a status may say; anything else reads idle. */
export const STATES: readonly CellState[] = [
	"invalid",
	"idle",
	"starting",
	"running",
	"stopped",
	"failed",
];

function stateOf(raw: unknown): CellState {
	const state = String(raw ?? "idle") as CellState;
	return STATES.includes(state) ? state : "idle";
}

/** One wire row of `table` under `key`, or null for one this build cannot read. */
export function coerceRow<T extends Table>(table: T, key: string, raw: unknown): RowOf[T] | null {
	if (!key || !raw || typeof raw !== "object" || Array.isArray(raw)) return null;
	const r = raw as Record<string, unknown>;
	if (table === "nodes") {
		const kind = typeof r.kind === "string" ? r.kind : "plane";
		if (!KINDS.includes(kind)) return null;
		const row: NodeRow = {
			id: key,
			kind: kind as NodeKind,
			classes: Array.isArray(r.classes) ? r.classes.map(String) : [],
			icon: str(r, "icon"),
			spec: str(r, "spec"),
			system: r.system === true,
			draws: typeof r.draws === "boolean" ? r.draws : null,
		};
		return row as RowOf[T];
	}
	if (table === "sources") return { id: key, source: str(r, "source") } as RowOf[T];
	if (table === "entries") {
		const row: EntryRow = {
			key,
			node: str(r, "node"),
			parent: str(r, "parent"),
			name: str(r, "name"),
			path: str(r, "path"),
			removed: r.removed === true,
		};
		return row as RowOf[T];
	}
	if (table === "runs") {
		const row: RunRow = {
			id: key,
			node: str(r, "node"),
			entry: str(r, "entry"),
			state: stateOf(r.state),
			error: r.error ? String(r.error) : "",
			started: num(r, "started"),
			ended: num(r, "ended"),
		};
		return row as RowOf[T];
	}
	return null;
}

/** Whether two rows say the same, so a reshipped row keeps its object. */
export function sameRow(a: Row, b: Row): boolean {
	const x = a as Record<string, unknown>;
	const y = b as Record<string, unknown>;
	const keys = Object.keys(x);
	if (keys.length !== Object.keys(y).length) return false;
	return keys.every((k) => {
		const u = x[k];
		const v = y[k];
		if (Array.isArray(u) && Array.isArray(v))
			return u.length === v.length && u.every((e, i) => e === v[i]);
		return u === v;
	});
}

/** A run's state as the status chrome reads it, keyed by the id it is about. */
export function statusOf(id: string, run: RunRow | null): CellStatus {
	return { cell_id: id, state: run?.state ?? "idle", error: run?.error || null };
}

/** Whether a node draws itself: a plane of class `web` (the viewer rule, ../slot/viewer.ts). */
export function drawsItself(node: Pick<NodeRow, "classes"> | null | undefined): boolean {
	return node?.classes.includes("web") ?? false;
}
