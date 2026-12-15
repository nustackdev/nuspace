// What the space store holds, and the wire coercion for it. Mirrors
// `nuspace/web/refs/space.py` `SpaceRef`.
//
// One node per id, the same record for a plane and a cell: what it is
// called, how it looks, what it keeps (`classes`) and where it sits
// (`parent`). A cell carries its source and whether it draws too, sent only
// to a frame that shows it (../cellframe). msgpack payloads arrive untyped,
// so every field is narrowed here and nowhere else.

import type { CellState, CellStatus } from "../plane/base/types";

/** What a node is: a plane, a cell, or the space row the sidebar roots on. */
export type NodeKind = "plane" | "cell" | "space";

const KINDS: readonly string[] = ["plane", "cell", "space"];

/** One node of the space, as `set_nodes` ships it. */
export type SpaceNode = {
	id: string;
	kind: NodeKind;
	/** Its name in its parent: required, unique among its siblings. */
	name: string;
	/** What it is shown as: its name, unless the server gives it another. */
	title: string;
	/** A stored icon spelling (../icon/parse.ts), "" for its gricon. */
	icon: string;
	/** The protocols it keeps: `web` makes a plane draw itself. */
	classes: string[];
	/** Protected: no delete, no transfer. */
	system: boolean;
	/** The plane it sits in, "" for none known. */
	parent: string;
	/** The registered spec it was made from, "" for none. The sidebar's icon fallback. */
	spec: string;
	/** Its prog's source: a shown cell's. Undefined while not sent. */
	source?: string;
	/** Whether its prog draws. Null when the server never said. */
	draws?: boolean | null;
};

function str(r: Record<string, unknown>, k: string): string {
	return typeof r[k] === "string" ? (r[k] as string) : "";
}

/** One wire node, or null for one with no id or a kind this build does not know. */
export function coerceNode(raw: unknown): SpaceNode | null {
	if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
	const r = raw as Record<string, unknown>;
	const id = str(r, "id");
	const kind = typeof r.kind === "string" ? r.kind : "plane";
	if (!id || !KINDS.includes(kind)) return null;
	const name = str(r, "name");
	const node: SpaceNode = {
		id,
		kind: kind as NodeKind,
		name,
		title: str(r, "title") || name,
		icon: str(r, "icon"),
		classes: Array.isArray(r.classes) ? r.classes.map(String) : [],
		system: r.system === true,
		parent: str(r, "parent"),
		spec: str(r, "spec"),
	};
	if (typeof r.source === "string") node.source = r.source;
	if ("draws" in r) node.draws = typeof r.draws === "boolean" ? r.draws : null;
	return node;
}

/** Whether two nodes say the same, so a reshipped node keeps its object. */
export function sameNode(a: SpaceNode, b: SpaceNode): boolean {
	return (
		a.id === b.id &&
		a.kind === b.kind &&
		a.name === b.name &&
		a.title === b.title &&
		a.icon === b.icon &&
		a.system === b.system &&
		a.parent === b.parent &&
		a.spec === b.spec &&
		a.source === b.source &&
		a.draws === b.draws &&
		a.classes.length === b.classes.length &&
		a.classes.every((c, i) => c === b.classes[i])
	);
}

/** Whether a node draws itself: a plane of class `web` (the viewer rule, ../slot/viewer.ts). */
export function drawsItself(node: Pick<SpaceNode, "classes"> | null | undefined): boolean {
	return node?.classes.includes("web") ?? false;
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

/** A wire status, keyed by the id it is about. */
export function coerceState(id: string, raw: Record<string, unknown>): CellStatus {
	const state = String(raw.state ?? "idle") as CellState;
	return {
		cell_id: id,
		state: STATES.includes(state) ? state : "idle",
		error: raw.error ? String(raw.error) : null,
	};
}
