// Plane wire types + coercion: what a pane's writes carry (`set_head`,
// `set_order` with its layout, `set_loaded`, `set_cell`, `set_cell_status`,
// `set_trail`, `set_absent`).
//
// msgpack payloads arrive untyped, so every field is narrowed here and nowhere
// else. Everything downstream can assume these shapes.
//
// A cell carries its classes, the protocols it keeps, read off its node. The
// core only routes by them (./intents.ts); what a class means is the sugar
// layer's (./sugar), the one place that knows any.
//
// Cell order is list position in the Plane's `cells` on the server, so cells
// arrive already in order and carry no `order` field to renormalise. On the
// web that order is membership only: the layout beside it is how they draw.

import { PLANE_WIDTHS, type PlaneWidth } from "../design";
import { coerceRun, type RunInfo } from "./info";

/** Which way the caret leaves an editor across a cell boundary. */
export type ExitDir = "up" | "down";

/** Fixed contract, shared with the out-of-process executor. Do not redesign. */
export type CellState = "invalid" | "idle" | "starting" | "running" | "stopped" | "failed";

export type CellStatus = {
	cell_id: string;
	state: CellState;
	error: string | null;
};

/**
 * One cell of the pane's plane. `loaded` when the plane's prog drives it in
 * the pane's run: then everything below is its node row and its exec, as
 * the server shipped them, kept live. A cell not loaded is a bare row by
 * name: every other field is empty, and nothing is shown on its behalf.
 */
export type Cell = {
	id: string;
	/** Its name in its plane: required, unique among the plane's. */
	name: string;
	/** The plane's prog drives it in this pane: its row and status are here. */
	loaded: boolean;
	/** The Nu program this cell stores. "" for a cell not loaded. */
	source: string;
	/** Whether its program draws (`"ui"` among its row's fabrics). Null when
	 *  it never said (an older cell, or not loaded): it may draw. */
	draws: boolean | null;
	/** The protocols it keeps, its node's classes: `["prose"]`. The only
	 *  thing a sugar (./sugar) binds to. */
	classes: string[];
	/** The spec it was made from, "" for none. */
	spec: string;
	/** Its icon, "" for none (the gricon of its id). */
	icon: string;
	/** Its node's meta, free for programs: rides along, nothing here reads it. */
	meta: Record<string, unknown>;
	/** Counts its source writes. */
	version: number;
	/** Epoch ms, null for never. */
	createdAt: number | null;
	modifiedAt: number | null;
	/** Its state in this pane's run: shown in its info, nowhere else. Idle when not loaded. */
	status: CellStatus;
	/** Its exec in this pane's run, null for none: its info's "Last run". */
	run: RunInfo | null;
};

// A cell carries no field list. The refs its program mounts arrive as
// ordinary nodes under the cell's own address and the browser learns them
// from the write stream -- see ./cell/address.ts, which is the one file that knows
// where that address is.

/**
 * The Plane's own settings, as the pane's `set_head` ships them. Open-ended: the
 * named keys are the ones the browser reads today, and anything else the
 * server adds rides along untouched so a `plane.web` flags merge never drops it.
 */
export type PlaneMeta = Record<string, unknown> & {
	/** Whether the Plane's own Cells can be authored from in here. The
	 *  Plane's call, never the Viewer's. */
	editable: boolean;
	/** How wide the plane runs in its pane, at most: doc, board or full. */
	width: PlaneWidth;
};

/**
 * Which viewer draws a plane, as `set_head` ships it: the web viewer for a
 * plane with ui, the inspector for one without (`Node.fabrics` picks,
 * server side). See ../viewer/Viewer.tsx.
 */
export type ViewerKind = "web" | "inspector";

/**
 * How a pane heads its plane, as `set_head` ships it: its title, whether
 * remove refuses it (`system`, so the pane offers no delete), its settings
 * (icon and web flags) and which viewer draws it.
 */
export type PaneHead = {
	title: string;
	system: boolean;
	meta: PlaneMeta;
	viewer: ViewerKind;
};

/** A wire head. Its flat fields fold into `meta`, which keeps them by name. */
export function coerceHead(raw: unknown): PaneHead {
	const r =
		raw && typeof raw === "object" && !Array.isArray(raw) ? (raw as Record<string, unknown>) : {};
	return {
		title: String(r.title ?? ""),
		system: r.system === true,
		meta: coerceMeta({
			editable: r.editable,
			width: r.width,
			icon: typeof r.icon === "string" ? r.icon : "",
		}),
		viewer: r.viewer === "inspector" ? "inspector" : "web",
	};
}

/** What a pane's plane draws with: its head and its cells, once both have landed. */
export type ActivePlane = {
	plane_id: string;
	title: string;
	meta: PlaneMeta;
	cells: Cell[];
	/** How the cells are drawn (`coerceLayout`). Left out, one cell per row in body, in `cells` order. */
	layout?: Layout;
	/** A protected plane: no cell is dropped onto it from another. */
	system?: boolean;
	/** Which viewer draws it. Left out, the web viewer. */
	viewer?: ViewerKind;
};

/** One step of a pane's trail: a plane above it, by id, title and icon (its `meta.icon`, "" for none). */
export type Crumb = { id: string; title: string; icon?: string };

/** A wire trail, top first. Entries with no id are dropped. */
export function coerceTrail(raw: unknown): Crumb[] {
	if (!Array.isArray(raw)) return [];
	const out: Crumb[] = [];
	for (const e of raw) {
		if (!e || typeof e !== "object") continue;
		const r = e as Record<string, unknown>;
		const id = String(r.id ?? "");
		if (id) out.push({ id, title: String(r.title ?? ""), icon: String(r.icon ?? "") });
	}
	return out;
}

/**
 * Why an open pane has no Plane to draw, as `set_absent.reason` ships it:
 * no Plane by that id (or a removed one). A plane without ui is never
 * absent: the inspector draws it.
 */
export type AbsentReason = "missing";

/** A wire reason, or null for one this browser does not know. */
export function coerceAbsent(raw: unknown): AbsentReason | null {
	return raw === "missing" ? raw : null;
}

/** One registered Cell, as the `/` menu offers it. `group` heads its
 *  section, `icon` is spelled as a plane's (../icon/parse.ts). */
export type CellSpec = {
	name: string;
	label: string;
	group?: string;
	icon?: string;
	description?: string;
	/** Free strings the spec carries. `default-for-<class>` marks what typing
	 *  creates for that class (./intents.ts `defaultSpecOf`). */
	tags?: string[];
};

/** `invalid` never compiled; `failed` ran and died. They read differently. */
export function isBad(s: CellState): boolean {
	return s === "invalid" || s === "failed";
}

export function isLive(s: CellState): boolean {
	return s === "running" || s === "starting";
}

// -- Coercion ----------------------------------------------------------------

const STATES: CellState[] = ["invalid", "idle", "starting", "running", "stopped", "failed"];

/**
 * The named flags default to false and the width to doc when absent or
 * unknown, whatever else is there.
 */
export function coerceMeta(raw: unknown): PlaneMeta {
	const r =
		raw && typeof raw === "object" && !Array.isArray(raw) ? (raw as Record<string, unknown>) : {};
	return {
		...r,
		editable: r.editable === true,
		width: PLANE_WIDTHS.includes(r.width as PlaneWidth) ? (r.width as PlaneWidth) : "doc",
	};
}

export function coerceStatus(raw: unknown): CellStatus | null {
	if (!raw || typeof raw !== "object") return null;
	const r = raw as Record<string, unknown>;
	const state = String(r.state ?? "idle") as CellState;
	return {
		cell_id: String(r.cell_id ?? ""),
		state: STATES.includes(state) ? state : "idle",
		error: r.error ? String(r.error) : null,
	};
}

/** Epoch seconds to epoch ms, null for none. */
function ms(v: unknown): number | null {
	return typeof v === "number" && Number.isFinite(v) && v > 0 ? v * 1000 : null;
}

/** Whether a row's fabrics say it draws, null when it never said. */
function drawsOf(r: Record<string, unknown>): boolean | null {
	if (typeof r.draws === "boolean") return r.draws;
	return Array.isArray(r.fabrics) ? r.fabrics.includes("ui") : null;
}

/** A bare row: a cell of the order the pane has not loaded. */
export function bareCell(id: string, name: string): Cell {
	return {
		id,
		name,
		loaded: false,
		source: "",
		draws: null,
		classes: [],
		spec: "",
		icon: "",
		meta: {},
		version: 0,
		createdAt: null,
		modifiedAt: null,
		status: { cell_id: id, state: "idle", error: null },
		run: null,
	};
}

/**
 * Wire cells: a `set_cell` row (`fabrics`, `version`, epoch seconds), or a
 * whole cell as a test hands one. `loaded` unless it says otherwise.
 */
export function coerceCells(raw: unknown): Cell[] {
	if (!Array.isArray(raw)) return [];
	const out: Cell[] = [];
	for (const b of raw) {
		if (!b || typeof b !== "object") continue;
		const r = b as Record<string, unknown>;
		const id = String(r.id ?? "");
		if (!id) continue;
		out.push({
			id,
			name: typeof r.name === "string" ? r.name : "",
			loaded: r.loaded !== false,
			source: String(r.source ?? ""),
			draws: drawsOf(r),
			classes: Array.isArray(r.classes) ? r.classes.map(String) : [],
			spec: typeof r.spec === "string" ? r.spec : "",
			icon: typeof r.icon === "string" ? r.icon : "",
			meta:
				r.meta && typeof r.meta === "object" && !Array.isArray(r.meta)
					? (r.meta as Record<string, unknown>)
					: {},
			version: typeof r.version === "number" ? r.version : 0,
			createdAt: ms(r.created_at),
			modifiedAt: ms(r.modified_at),
			status: coerceStatus(r.status) ?? {
				cell_id: id,
				state: "idle",
				error: null,
			},
			run: r.run && typeof r.run === "object" ? coerceRun(r.run) : null,
		});
	}
	return out;
}

// -- Layout ------------------------------------------------------------------
//
// How a web plane arranges its cells, as `set_order` ships it beside them
// (`nuspace/web/ops/layout`): five areas, each rows top to bottom. `body` is
// the scrolling middle, `top` and `bottom` stick to the pane's edges while it
// scrolls, `left` and `right` are rails beside it. A row is one cell alone or
// a strip of columns side by side at their shares, the cells of a column
// stacked; a rail holds cell rows only. Reconciled on the server against the
// same cells, so every cell sits in exactly one row of one area. No ids: a
// row is named by its first cell. The pure logic over it is ./layout/model.ts.

/** One of a pane's five layout areas. */
export type Area = "top" | "left" | "body" | "right" | "bottom";

/** Every area, in reading order: what the keyboard walks and the reconcile reads. */
export const AREAS: readonly Area[] = ["top", "left", "body", "right", "bottom"];

/** The rails beside body: one column of cell rows, never a strip. */
export const RAILS: readonly Area[] = ["left", "right"];

/** Whether `area` is a rail (cell rows only). */
export function isRail(area: Area): boolean {
	return area === "left" || area === "right";
}

/** One column of a strip: its cells top to bottom, and its share of the strip's width. */
export type LayoutColumn = { cells: string[]; share: number };

/** A cell alone on its row. */
export type CellRow = { kind: "cell"; cell: string };

/** Columns side by side, at their shares (summing to 1). */
export type StripRow = { kind: "strip"; columns: LayoutColumn[] };

export type LayoutRow = CellRow | StripRow;

/** A plane's layout: every area's rows. Every key is there (an empty area is `[]`). */
export type Layout = Record<Area, LayoutRow[]>;

/** A layout with no rows in any area. */
export function emptyLayout(): Layout {
	return { top: [], left: [], body: [], right: [], bottom: [] };
}

// The shape check and the reconcile below mirror the server's
// (`nuspace/web/ops/layout/model.py`) step for step, so both read any value
// the same way: the shared case table (./layout/cases.json) runs on both.

/** How far a strip's shares may be off 1, for floats added up. The server's `SHARE_SLACK`. */
const SHARE_SLACK = 1e-3;

function isDict(v: unknown): v is Record<string, unknown> {
	return !!v && typeof v === "object" && !Array.isArray(v);
}

function hasKeys(r: Record<string, unknown>, keys: readonly string[]): boolean {
	const held = Object.keys(r);
	return held.length === keys.length && keys.every((k) => k in r);
}

function isFraction(v: unknown): v is number {
	return typeof v === "number" && Number.isFinite(v) && v > 0 && v <= 1;
}

function isColumn(c: unknown): c is LayoutColumn {
	if (!isDict(c) || !hasKeys(c, ["cells", "share"])) return false;
	const cells = c.cells;
	if (!Array.isArray(cells) || cells.length === 0) return false;
	if (!cells.every((id) => typeof id === "string" && id !== "")) return false;
	return isFraction(c.share);
}

/** Whether `row` is on the shape: a cell row, or a strip of columns whose shares sum to 1. */
function isRow(row: unknown): row is LayoutRow {
	if (!isDict(row)) return false;
	if (row.kind === "cell") {
		return hasKeys(row, ["kind", "cell"]) && typeof row.cell === "string" && row.cell !== "";
	}
	if (row.kind === "strip") {
		if (!hasKeys(row, ["kind", "columns"])) return false;
		const columns = row.columns;
		if (!Array.isArray(columns) || columns.length === 0 || !columns.every(isColumn)) return false;
		const total = columns.reduce((a: number, c: LayoutColumn) => a + c.share, 0);
		return Math.abs(total - 1) <= SHARE_SLACK;
	}
	return false;
}

/**
 * A row on the shape kept to `live` cells not `seen`, `seen` taking them,
 * by the strip rules: an empty column goes, the rest rescale to sum 1 (only
 * when one went), a strip left with one cell reads as a cell row, an empty
 * one goes (null).
 */
function keptRow(row: LayoutRow, live: Set<string>, seen: Set<string>): LayoutRow | null {
	if (row.kind === "cell") {
		if (!live.has(row.cell) || seen.has(row.cell)) return null;
		seen.add(row.cell);
		return { kind: "cell", cell: row.cell };
	}
	let columns: LayoutColumn[] = [];
	for (const column of row.columns) {
		const kept: string[] = [];
		for (const id of column.cells) {
			if (live.has(id) && !seen.has(id)) {
				seen.add(id);
				kept.push(id);
			}
		}
		if (kept.length) columns.push({ cells: kept, share: column.share });
	}
	if (columns.length !== row.columns.length) {
		const total = columns.reduce((a, c) => a + c.share, 0);
		columns = columns.map((c) => ({ ...c, share: c.share / total }));
	}
	const held = columns.flatMap((c) => c.cells);
	if (held.length === 0) return null;
	if (held.length === 1) return { kind: "cell", cell: held[0] };
	return { kind: "strip", columns };
}

/**
 * A wire layout, kept to `cells`, the same reconcile the server runs:
 *
 * - a plain list of rows (an older value) reads as body;
 * - one pass over the areas in reading order (`AREAS`), one `seen` set: a
 *   cell not in `cells` is dropped (then the strip rules), a cell in two
 *   places stays with the first in reading order;
 * - an area that is not a list is dropped whole, a row off the shape is
 *   dropped, a strip in a rail is dropped: their cells then go last;
 * - a cell no area holds goes last in body, its own row, in `cells` order.
 *
 * That last never happens with a server that ships the layout reconciled;
 * with none (an older one, a test) every cell is its own row in body, in
 * `cells` order.
 */
export function coerceLayout(raw: unknown, cells: readonly { id: string }[]): Layout {
	const live = new Set(cells.map((c) => c.id));
	const seen = new Set<string>();
	const areas: Record<string, unknown> = Array.isArray(raw)
		? { body: raw }
		: isDict(raw)
			? raw
			: {};
	const out = emptyLayout();
	for (const area of AREAS) {
		const rows = areas[area];
		if (!Array.isArray(rows)) continue;
		for (const row of rows) {
			if (!isRow(row) || (isRail(area) && row.kind !== "cell")) continue;
			const kept = keptRow(row, live, seen);
			if (kept) out[area].push(kept);
		}
	}
	for (const c of cells) {
		if (seen.has(c.id)) continue;
		seen.add(c.id);
		out.body.push({ kind: "cell", cell: c.id });
	}
	return out;
}
