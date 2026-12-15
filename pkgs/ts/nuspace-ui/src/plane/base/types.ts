// The plane editor's types: a cell as the editor reads it (./cells.ts builds
// it off the space store), its status, the `/` menu's entries, and the
// layout the PlaneRef's `arrangement.rows` prop carries, with its coercion (./ref.ts
// reads the props through it).
//
// A cell carries its classes, the protocols it keeps, read off its node. The
// core only routes by them (./intents.ts); what a class means is the sugar
// layer's (../cells/sugar), the one place that knows any.

/** Which way the caret leaves an editor across a cell boundary. */
export type ExitDir = "up" | "down";

/** Fixed contract, shared with the out-of-process executor. Do not redesign. */
export type CellState = "invalid" | "idle" | "starting" | "running" | "stopped" | "failed";

export type CellStatus = {
	cell_id: string;
	state: CellState;
	error: string | null;
};

export type Cell = {
	id: string;
	/** Its name in its plane: required, unique among the plane's. */
	name: string;
	/** The Nu program this cell stores. */
	source: string;
	/** Whether its program draws, as the server worked out from the source.
	 *  Null when it never said (an older cell): it may draw. */
	draws: boolean | null;
	/** The protocols it keeps, read Nu side off the spec it was made from:
	 *  `["prose"]`. Empty for a cell made from no spec. The only thing a
	 *  sugar (../cells/sugar) binds to. */
	classes: string[];
	/** Never null. Every cell compiles, runs and is supervised. */
	status: CellStatus;
};

// A cell carries no field list. The refs its program mounts arrive as
// ordinary nodes under the cell's own address and the browser learns them
// from the write stream -- see ../../slot/address.ts, which is the one file that knows
// where that address is.

/** One step of a slot's trail: a plane above it, by id, title and icon ("" for none). */
export type Crumb = { id: string; title: string; icon?: string };

/** One registered Cell, as the `/` menu offers it. `group` heads its
 *  section, `icon` is spelled as a plane's (../../icon/parse.ts). */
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

// -- Layout ------------------------------------------------------------------
//
// How a Layout plane arranges its cells, as its prog paints the PlaneRef's
// `arrangement.rows` prop (`nuspace/web/refs/plane/layout.py` checks the shape): rows
// top to bottom, each one cell alone or a strip of columns side by side at
// their shares, the cells of a column stacked. Reconciled by the prog
// against the same cells, so every cell sits in exactly one row. No ids: a
// row is named by its first cell. The pure logic over it is
// ../arrangement/layout/model.ts.

/** One column of a strip: its cells top to bottom, and its share of the strip's width. */
export type LayoutColumn = { cells: string[]; share: number };

/** A cell alone on its row. */
export type CellRow = { kind: "cell"; cell: string };

/** Columns side by side, at their shares (summing to 1). */
export type StripRow = { kind: "strip"; columns: LayoutColumn[] };

export type LayoutRow = CellRow | StripRow;

function coerceColumns(raw: unknown, live: Set<string>, seen: Set<string>): LayoutColumn[] {
	if (!Array.isArray(raw)) return [];
	const out: LayoutColumn[] = [];
	for (const c of raw) {
		if (!c || typeof c !== "object") continue;
		const r = c as Record<string, unknown>;
		const cells = (Array.isArray(r.cells) ? r.cells : [])
			.map(String)
			.filter((id) => live.has(id) && !seen.has(id));
		for (const id of cells) seen.add(id);
		const share = typeof r.share === "number" && r.share > 0 ? r.share : 0;
		if (cells.length && share) out.push({ cells, share });
	}
	const total = out.reduce((a, c) => a + c.share, 0);
	return out.map((c) => ({ ...c, share: c.share / total }));
}

/**
 * A wire layout, kept to `cells`: what names no live cell, or one an earlier
 * row holds, is dropped; a strip left with one cell reads as a cell row. A
 * cell no row holds goes last on its own. That never happens with a prog
 * that paints the layout reconciled; with none (a test) every cell is its
 * own row, in `cells` order.
 */
export function coerceLayout(raw: unknown, cells: readonly { id: string }[]): LayoutRow[] {
	const live = new Set(cells.map((c) => c.id));
	const seen = new Set<string>();
	const out: LayoutRow[] = [];
	for (const e of Array.isArray(raw) ? raw : []) {
		if (!e || typeof e !== "object") continue;
		const r = e as Record<string, unknown>;
		if (r.kind === "cell") {
			const cell = typeof r.cell === "string" ? r.cell : "";
			if (!live.has(cell) || seen.has(cell)) continue;
			seen.add(cell);
			out.push({ kind: "cell", cell });
		} else if (r.kind === "strip") {
			const columns = coerceColumns(r.columns, live, seen);
			const held = columns.flatMap((c) => c.cells);
			if (held.length === 1) out.push({ kind: "cell", cell: held[0] });
			else if (held.length > 1) out.push({ kind: "strip", columns });
		}
	}
	for (const c of cells) if (!seen.has(c.id)) out.push({ kind: "cell", cell: c.id });
	return out;
}
