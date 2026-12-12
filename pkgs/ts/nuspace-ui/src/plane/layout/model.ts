// The plane layout, browser side, in plain functions: where a cell sits, the
// order the keyboard reads, and the new layout a drop, a key, a resize, a
// move or a create sends.
//
// The layout is the server's (`nuspace/web/ops/layout`), shipped reconciled
// with the cells (../types.ts `Layout`): five areas (`AREAS`), each rows top
// to bottom, a row one cell alone or a strip of columns at their shares,
// cells stacked in a column. The rails (`left`, `right`) hold cell rows only.
// No row carries an id: a row is named by the first cell it holds
// (`rowKey`), a column by its place in its row. Every change is worked out
// here as the whole new layout, every area, and sent whole (../ops.ts
// `layout.set`, or `layout.transfer` / `cell.create` with it); the next
// `set_order` draws what the server made of it, reconciled again there.
//
// Every function is pure: a new layout out, the one given left as it was.
//
// ## Reading order
//
// The plane core is a document: the caret, the selection and the input
// lines walk cells one after another. On a laid out plane that order is
// the layout's, area by area in `AREAS` order (top, left, body, right,
// bottom), row by row, a strip column by column (`readingOrder`), so Down
// from the last cell of a strip's first column goes to the top of the next
// column, and on past the strip.
//
// ## Drops (`dropOp`, `placed`)
//
// A drag carries a cell (off its grip), and lands on a spot, read off the
// pointer as the target pane draws it (./drag.ts). Indices are within the
// spot's `area`:
//
//   gap      between two rows, `index` the row it lands before (the count
//            of rows for the end)
//   side     the left or right of a cell: a cell alone becomes a strip with
//            it, a cell in a strip gets a new column on that side of its own.
//            Never in a rail (null)
//   column   into a strip's column, `index` among its cells as drawn
//   area     an area, empty or not: the cell its only row, or its last
//   end      the end of a plane, from its row in the sidebar: last in body
//
// One rule for every spot, on the target's layout: the cell taken out where
// it was (by the strip rules, in whatever area), then put at the spot.
// Within the plane that is a `layout.set`; onto another open pane a
// `layout.transfer` with the target's layout (beside a cell there too); onto
// a sidebar row a plain `cell.transfer`, the server putting it last in body
// there. A drop that changes no cell's place is null: no mark, nothing sent.

import type { LayoutOp } from "../ops";
import {
	AREAS,
	type Area,
	emptyLayout,
	isRail,
	type Layout,
	type LayoutColumn,
	type LayoutRow,
} from "../types";

/** What is being dragged: one cell, off its grip. */
export type Source = { kind: "cell"; plane: string; cell: string };

export type Side = "left" | "right";

/** Where a drag would land. Indices are within `area`, as the target pane draws it; a row is its key. */
export type Spot =
	| { kind: "gap"; plane: string; area: Area; index: number }
	| { kind: "side"; plane: string; area: Area; cell: string; side: Side }
	| { kind: "column"; plane: string; area: Area; row: string; column: number; index: number }
	| { kind: "area"; plane: string; area: Area }
	| { kind: "end"; plane: string };

/** Where a cell sits: its area, its row's position there, and in a strip its column and place there. */
export type Seat = { area: Area; at: number; row: LayoutRow; column: number; index: number };

/** `layout` with `area`'s rows swapped for `rows`, the other areas as they were. */
function withArea(layout: Layout, area: Area, rows: LayoutRow[]): Layout {
	return { ...layout, [area]: rows };
}

// -- Reading ------------------------------------------------------------------

/** One cell row per cell, in order, all in body: the layout of a plane that ships none. */
export function plainLayout(cells: readonly { id: string }[]): Layout {
	return { ...emptyLayout(), body: cells.map((c) => ({ kind: "cell", cell: c.id })) };
}

/** The cells a row holds, in reading order: a strip's column by column. */
export function rowCells(row: LayoutRow): string[] {
	return row.kind === "cell" ? [row.cell] : row.columns.flatMap((c) => c.cells);
}

/** What names a row: its first cell. A cell sits in one row, so it is unique across areas. */
export function rowKey(row: LayoutRow): string {
	return row.kind === "cell" ? row.cell : (row.columns[0]?.cells[0] ?? "");
}

/** The cells of one area's rows, row by row, a strip column by column. */
export function areaCells(rows: readonly LayoutRow[]): string[] {
	return rows.flatMap(rowCells);
}

/** Every cell of the layout, area by area in `AREAS` order, row by row, a strip column by column. */
export function readingOrder(layout: Layout): string[] {
	return AREAS.flatMap((a) => areaCells(layout[a]));
}

/**
 * Where a line opened above each cell goes: after the cell drawn right above
 * it in its area (an input line opens under a cell), or null for the top of
 * the plane (body's first row: a create after null lands there). A cell
 * under a strip, at the top of a strip's column, or first in an area other
 * than body, has no such cell: the line would not open over this cell, so it
 * is left out.
 */
export function linesAbove(layout: Layout): Map<string, string | null> {
	const above = new Map<string, string | null>();
	for (const area of AREAS) {
		const rows = layout[area];
		rows.forEach((row, i) => {
			if (row.kind === "cell") {
				const prev = rows[i - 1];
				if (!prev) {
					if (area === "body") above.set(row.cell, null);
				} else if (prev.kind === "cell") above.set(row.cell, prev.cell);
				return;
			}
			for (const col of row.columns) {
				col.cells.forEach((c, j) => {
					if (j > 0) above.set(c, col.cells[j - 1]);
				});
			}
		});
	}
	return above;
}

/** `cells` in the layout's reading order. A cell it does not hold keeps last, in its order. */
export function inReadingOrder<T extends { id: string }>(cells: readonly T[], layout: Layout): T[] {
	const at = new Map(readingOrder(layout).map((id, i) => [id, i]));
	const last = at.size;
	return [...cells].sort((a, b) => (at.get(a.id) ?? last) - (at.get(b.id) ?? last));
}

/** Where `cell` sits in one area's rows, null when none holds it. */
function seatIn(rows: readonly LayoutRow[], area: Area, cell: string): Seat | null {
	for (let at = 0; at < rows.length; at++) {
		const row = rows[at];
		if (row.kind === "cell") {
			if (row.cell === cell) return { area, at, row, column: 0, index: 0 };
			continue;
		}
		for (let column = 0; column < row.columns.length; column++) {
			const index = row.columns[column].cells.indexOf(cell);
			if (index >= 0) return { area, at, row, column, index };
		}
	}
	return null;
}

/** Where `cell` sits, null when no area holds it. */
export function seatOf(layout: Layout, cell: string): Seat | null {
	for (const area of AREAS) {
		const seat = seatIn(layout[area], area, cell);
		if (seat) return seat;
	}
	return null;
}

/** The area holding `cell`, null when none does. */
export function areaOf(layout: Layout, cell: string): Area | null {
	return seatOf(layout, cell)?.area ?? null;
}

/** Whether two layouts place every cell the same way, in the same areas, shares aside. */
export function sameCells(a: Layout, b: Layout): boolean {
	const shape = (layout: Layout) =>
		JSON.stringify(
			AREAS.map((area) =>
				layout[area].map((r) => (r.kind === "cell" ? r.cell : r.columns.map((c) => c.cells))),
			),
		);
	return shape(a) === shape(b);
}

// -- Strip rules ----------------------------------------------------------------

/** `columns` with no empty one, the shares left scaled back to sum 1 when one went. */
function pruned(columns: readonly LayoutColumn[]): LayoutColumn[] {
	const kept = columns.filter((c) => c.cells.length > 0);
	if (kept.length === columns.length) return kept;
	const total = kept.reduce((a, c) => a + c.share, 0);
	return kept.map((c) => ({ ...c, share: total > 0 ? c.share / total : 1 / kept.length }));
}

/** `columns` with `cell` taken out, by the strip rules: an empty column goes, the rest rescale. */
export function withoutCell(columns: readonly LayoutColumn[], cell: string): LayoutColumn[] {
	return pruned(columns.map((c) => ({ ...c, cells: c.cells.filter((id) => id !== cell) })));
}

/** `columns` with a new column of `cells` at `at`: it takes 1 / n of the width, the rest give it up in proportion. */
export function withColumn(
	columns: readonly LayoutColumn[],
	at: number,
	cells: string[],
): LayoutColumn[] {
	const n = columns.length + 1;
	const out = columns.map((c) => ({ ...c, share: (c.share * (n - 1)) / n }));
	out.splice(at, 0, { cells, share: 1 / n });
	return out;
}

/** A row of `columns`: none for no cell, a cell row for one, else a strip. */
function rowOf(columns: LayoutColumn[]): LayoutRow | null {
	const held = columns.flatMap((c) => c.cells);
	if (held.length === 0) return null;
	if (held.length === 1) return { kind: "cell", cell: held[0] };
	return { kind: "strip", columns };
}

/** Shares from sizes (any scale), summing to 1: the last takes what rounding left. */
export function sharesOf(sizes: readonly number[]): number[] {
	const total = sizes.reduce((a, s) => a + s, 0);
	if (!(total > 0)) return sizes.map(() => 1 / sizes.length);
	const out = sizes.map((s) => Math.round((s / total) * 1e6) / 1e6);
	out[out.length - 1] = 1 - out.slice(0, -1).reduce((a, s) => a + s, 0);
	return out;
}

/** Whether two share lists are the same, to within what a resize would mean. */
export function sameShares(a: readonly number[], b: readonly number[]): boolean {
	return a.length === b.length && a.every((s, i) => Math.abs(s - b[i]) < 1e-4);
}

/** The layout with strip `key` (in whatever area) at `shares`, or null when that is what it has. */
export function resized(layout: Layout, key: string, shares: readonly number[]): Layout | null {
	for (const area of AREAS) {
		const rows = layout[area];
		const at = rows.findIndex((r) => rowKey(r) === key);
		if (at < 0) continue;
		const strip = rows[at];
		if (strip.kind !== "strip" || shares.length !== strip.columns.length) return null;
		if (
			sameShares(
				strip.columns.map((c) => c.share),
				shares,
			)
		)
			return null;
		const columns = strip.columns.map((c, i) => ({ cells: [...c.cells], share: shares[i] }));
		return withArea(
			layout,
			area,
			rows.map((r, i) => (i === at ? { kind: "strip", columns } : r)),
		);
	}
	return null;
}

// -- Placing one cell -----------------------------------------------------------

/** Every area's rows with `cell` taken out, by the strip rules. A row left empty is null, so positions keep. */
type Holed = Record<Area, (LayoutRow | null)[]>;

function takenOut(layout: Layout, cell: string): Holed {
	const out = {} as Holed;
	for (const area of AREAS) {
		out[area] = layout[area].map((row) => {
			if (row.kind === "cell") return row.cell === cell ? null : row;
			if (!row.columns.some((c) => c.cells.includes(cell))) return row;
			return rowOf(withoutCell(row.columns, cell));
		});
	}
	return out;
}

/** A holed layout with its holes closed. */
function present(holed: Holed): Layout {
	const out = emptyLayout();
	for (const area of AREAS) out[area] = holed[area].filter((r): r is LayoutRow => r !== null);
	return out;
}

/**
 * `layout` with `cell` at `spot`, out of wherever it was. Null for a spot
 * that is not there or not offered (a strip in a rail), or that leaves
 * every cell where it was. Works for a cell of this plane and for one
 * coming from another (which it holds nowhere): the target's layout either
 * way.
 */
export function placed(layout: Layout, cell: string, spot: Spot): Layout | null {
	const out = placedAt(layout, cell, spot);
	return out && !sameCells(out, layout) ? out : null;
}

function placedAt(layout: Layout, cell: string, spot: Spot): Layout | null {
	const alone: LayoutRow = { kind: "cell", cell };
	if (spot.kind === "end" || spot.kind === "area") {
		const holed = takenOut(layout, cell);
		holed[spot.kind === "end" ? "body" : spot.area].push(alone);
		return present(holed);
	}
	const area = spot.area;
	if (spot.kind === "gap") {
		if (spot.index < 0 || spot.index > layout[area].length) return null;
		const holed = takenOut(layout, cell);
		holed[area].splice(spot.index, 0, alone);
		return present(holed);
	}
	if (isRail(area)) return null;
	if (spot.kind === "side") {
		if (spot.cell === cell) return null;
		const holed = takenOut(layout, cell);
		const rows = holed[area];
		const at = rows.findIndex((r) => r !== null && rowCells(r).includes(spot.cell));
		const target = rows[at];
		if (!target) return null;
		if (target.kind === "cell") {
			const pair = spot.side === "left" ? [cell, target.cell] : [target.cell, cell];
			rows[at] = { kind: "strip", columns: pair.map((id) => ({ cells: [id], share: 0.5 })) };
		} else {
			const k = target.columns.findIndex((c) => c.cells.includes(spot.cell));
			const columns = withColumn(target.columns, spot.side === "left" ? k : k + 1, [cell]);
			rows[at] = { kind: "strip", columns };
		}
		return present(holed);
	}
	return intoColumn(layout, cell, area, spot.row, spot.column, spot.index);
}

/** `cell` into column `column` of strip `key` in `area` at `index` as drawn, out of wherever it was. */
function intoColumn(
	layout: Layout,
	cell: string,
	area: Area,
	key: string,
	column: number,
	index: number,
): Layout | null {
	const at = layout[area].findIndex((r) => rowKey(r) === key);
	const strip = layout[area][at];
	if (strip?.kind !== "strip" || !strip.columns[column]) return null;
	// The strip's own columns with the cell out but none pruned yet, so a
	// column it empties going never shifts the one it lands in.
	const columns = strip.columns.map((c) => ({ ...c, cells: [...c.cells] }));
	const from = seatIn([strip], area, cell);
	if (from) columns[from.column].cells.splice(from.index, 1);
	const to = from && from.column === column && from.index < index ? index - 1 : index;
	const cells = columns[column].cells;
	cells.splice(Math.max(0, Math.min(to, cells.length)), 0, cell);
	const holed = takenOut(layout, cell);
	holed[area][at] = rowOf(pruned(columns));
	return present(holed);
}

/**
 * The layout with `cell` out of where it is and last in `area`: the menu's
 * "Move to". Null for a cell no area holds, or one already last there.
 */
export function movedTo(layout: Layout, cell: string, area: Area): Layout | null {
	if (!seatOf(layout, cell)) return null;
	return placed(layout, cell, { kind: "area", plane: "", area });
}

/**
 * What a drop of `source` on `spot` sends, or null for one that changes
 * nothing or is not offered. `from` is the source plane's layout, `to` the
 * target's (the same one within a plane).
 */
export function dropOp(source: Source, spot: Spot, from: Layout, to: Layout): LayoutOp | null {
	const cell = source.cell;
	if (source.plane !== spot.plane) {
		const plane_id = spot.plane;
		if (spot.kind === "end") return { op: "cell.transfer", args: { cell_id: cell, plane_id } };
		const layout = placed(to, cell, spot);
		return layout ? { op: "layout.transfer", args: { cell_id: cell, plane_id, layout } } : null;
	}
	if (spot.kind === "end" || !seatOf(from, cell)) return null;
	const layout = placed(from, cell, spot);
	return layout ? { op: "layout.set", args: { layout } } : null;
}

// -- Creating -------------------------------------------------------------------

/**
 * `layout` with a new cell `cell` made after cell `after`, in `after`'s
 * area (null: the top of body). After a cell alone, its own row under it;
 * after a cell in a strip, under it in its column, at any depth; after the
 * area's last cell, its own row at the area's end (the end line's create).
 * An `after` no area holds is the end of body.
 */
export function withNewCell(layout: Layout, cell: string, after: string | null): Layout {
	const alone: LayoutRow = { kind: "cell", cell };
	if (after === null) return withArea(layout, "body", [alone, ...layout.body]);
	const seat = seatOf(layout, after);
	if (!seat) return withArea(layout, "body", [...layout.body, alone]);
	const rows = layout[seat.area];
	const order = areaCells(rows);
	if (seat.row.kind === "cell" || order[order.length - 1] === after) {
		const out = [...rows];
		out.splice(seat.at + 1, 0, alone);
		return withArea(layout, seat.area, out);
	}
	const columns = seat.row.columns.map((c, k) =>
		k === seat.column
			? {
					...c,
					cells: [...c.cells.slice(0, seat.index + 1), cell, ...c.cells.slice(seat.index + 1)],
				}
			: c,
	);
	return withArea(
		layout,
		seat.area,
		rows.map((r, i) => (i === seat.at ? { kind: "strip", columns } : r)),
	);
}

// -- Keys -----------------------------------------------------------------------

/**
 * The layout with the rows holding `selected` moved one row up (`dir` -1) or
 * down, as a block, within their area: never across. Null at the area's
 * edge, for no selection, or for one spread over more than one area.
 */
export function stepRows(layout: Layout, selected: readonly string[], dir: -1 | 1): Layout | null {
	const sel = new Set(selected);
	const held = AREAS.filter((a) => layout[a].some((r) => rowCells(r).some((c) => sel.has(c))));
	if (held.length !== 1) return null;
	const area = held[0];
	const rows = layout[area];
	const picked = rows.filter((r) => rowCells(r).some((c) => sel.has(c)));
	const first = rows.indexOf(picked[0]);
	const last = rows.indexOf(picked[picked.length - 1]);
	if (dir < 0 ? first === 0 : last === rows.length - 1) return null;
	const anchor = rows[dir < 0 ? first - 1 : last + 1];
	const rest = rows.filter((r) => !picked.includes(r));
	rest.splice(rest.indexOf(anchor) + (dir < 0 ? 0 : 1), 0, ...picked);
	return withArea(layout, area, rest);
}

/**
 * The layout a new cell order asks for: in each area, each row where the
 * first of its cells now is. Rows keep their area; a strip moves as one,
 * wherever its cells were sent. Null when that is the order they have.
 */
export function rowsInOrder(layout: Layout, cells: readonly string[]): Layout | null {
	const at = new Map(cells.map((id, i) => [id, i]));
	const unsent = Number.MAX_SAFE_INTEGER;
	const first = (row: LayoutRow) => Math.min(...rowCells(row).map((c) => at.get(c) ?? unsent));
	let changed = false;
	const out = emptyLayout();
	for (const area of AREAS) {
		const rows = layout[area];
		out[area] = rows
			.map((row, i) => ({ row, key: first(row), i }))
			.sort((a, b) => a.key - b.key || a.i - b.i)
			.map((x) => x.row);
		if (!out[area].every((r, i) => r === rows[i])) changed = true;
	}
	return changed ? out : null;
}
