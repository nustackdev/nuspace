// The rows of a Page in plain functions: where a Block sits, the order the
// keyboard reads, and the new rows that a drop, a key or a resize makes.
//
// The Page's program keeps the rows, and sends them with each of its Blocks
// once (`Row`, ../../core/wire.ts). A row or a column has no id: a row is named
// by the first Block it holds (`rowKey`), a column by its place in its row.
// Every change is worked out here as all the new rows, and sent whole. What is
// drawn next is what the program made of them.
//
// Every function is pure: new rows out, the rows given left as they were.
//
// The Page is a document: the caret, the selection and the input lines walk
// its Blocks one after another. That order is row by row, a strip column by
// column (`readingOrder`), so Down from the last Block of a column goes to the
// top of the next one, and on past the strip.
//
// A drag lands on a spot, read off the pointer (./drag.ts):
//
//   gap      between two rows, `index` the row it lands before (the count
//            of rows for the end)
//   side     the left or right of a Block: one alone becomes a strip with
//            it, one in a strip gets a new column on that side of its own
//   column   into a strip's column, `index` among its Blocks as drawn
//
// One rule for every spot: the Block is taken out where it was, by the strip
// rules, then put at the spot. A drop that changes no Block's place is null:
// no mark, nothing sent.

import type { BlockColumn, Row } from "../../core/wire";

export type Side = "left" | "right";

/** Where a drag would land. Indices are as the Page draws its rows; a row is its key. */
export type Spot =
	| { kind: "gap"; index: number }
	| { kind: "side"; block: string; side: Side }
	| { kind: "column"; row: string; column: number; index: number };

/** Where a Block sits: its row's position, and in a strip its column and place there. */
export type Seat = { at: number; row: Row; column: number; index: number };

// -- Reading ------------------------------------------------------------------

/** The Blocks a row holds, in reading order: a strip's column by column. */
export function rowBlocks(row: Row): string[] {
	return row.kind === "block" ? [row.block] : row.columns.flatMap((c) => c.blocks);
}

/** What names a row: its first Block. A Block sits in one row, so it is unique. */
export function rowKey(row: Row): string {
	return row.kind === "block" ? row.block : (row.columns[0]?.blocks[0] ?? "");
}

/** Every Block of the layout, row by row, a strip column by column. */
export function readingOrder(layout: readonly Row[]): string[] {
	return layout.flatMap(rowBlocks);
}

/**
 * Where a line opened above each Block goes: after the Block drawn right above
 * it (an input line opens under a Block), or null for the top of the Page.
 * A Block under a strip, or at the top of a strip's column, has no such Block:
 * the line under the one before it opens inside the strip, not over this
 * Block, so it is left out.
 */
export function linesAbove(layout: readonly Row[]): Map<string, string | null> {
	const above = new Map<string, string | null>();
	layout.forEach((row, i) => {
		if (row.kind === "block") {
			const prev = layout[i - 1];
			if (!prev) above.set(row.block, null);
			else if (prev.kind === "block") above.set(row.block, prev.block);
			return;
		}
		for (const col of row.columns) {
			col.blocks.forEach((c, j) => {
				if (j > 0) above.set(c, col.blocks[j - 1]);
			});
		}
	});
	return above;
}

/** Where `block` sits, null when no row holds it. */
export function seatOf(layout: readonly Row[], block: string): Seat | null {
	for (let at = 0; at < layout.length; at++) {
		const row = layout[at];
		if (row.kind === "block") {
			if (row.block === block) return { at, row, column: 0, index: 0 };
			continue;
		}
		for (let column = 0; column < row.columns.length; column++) {
			const index = row.columns[column].blocks.indexOf(block);
			if (index >= 0) return { at, row, column, index };
		}
	}
	return null;
}

/** Whether two lists of rows place every Block the same way, shares aside. */
export function sameBlocks(a: readonly Row[], b: readonly Row[]): boolean {
	const shape = (rows: readonly Row[]) =>
		JSON.stringify(
			rows.map((r) => (r.kind === "block" ? r.block : r.columns.map((c) => c.blocks))),
		);
	return shape(a) === shape(b);
}

// -- Strip rules ----------------------------------------------------------------

/** `columns` with no empty one, the shares left scaled back to sum 1 when one went. */
function pruned(columns: readonly BlockColumn[]): BlockColumn[] {
	const kept = columns.filter((c) => c.blocks.length > 0);
	if (kept.length === columns.length) return kept;
	const total = kept.reduce((a, c) => a + c.share, 0);
	return kept.map((c) => ({ ...c, share: total > 0 ? c.share / total : 1 / kept.length }));
}

/** `columns` with `block` taken out, by the strip rules: an empty column goes, the rest rescale. */
export function withoutBlock(columns: readonly BlockColumn[], block: string): BlockColumn[] {
	return pruned(columns.map((c) => ({ ...c, blocks: c.blocks.filter((id) => id !== block) })));
}

/** `columns` with a new column of `blocks` at `at`: it takes 1 / n of the width, the rest give it up in proportion. */
export function withColumn(
	columns: readonly BlockColumn[],
	at: number,
	blocks: string[],
): BlockColumn[] {
	const n = columns.length + 1;
	const out = columns.map((c) => ({ ...c, share: (c.share * (n - 1)) / n }));
	out.splice(at, 0, { blocks, share: 1 / n });
	return out;
}

/** A row of `columns`: none for no Block, a Block row for one, else a strip. */
function rowOf(columns: BlockColumn[]): Row | null {
	const held = columns.flatMap((c) => c.blocks);
	if (held.length === 0) return null;
	if (held.length === 1) return { kind: "block", block: held[0] };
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

/** The rows with strip `key` at `shares`, or null when that is what it has. */
export function resized(
	layout: readonly Row[],
	key: string,
	shares: readonly number[],
): Row[] | null {
	const at = layout.findIndex((r) => rowKey(r) === key);
	const strip = layout[at];
	if (strip?.kind !== "strip" || shares.length !== strip.columns.length) return null;
	if (
		sameShares(
			strip.columns.map((c) => c.share),
			shares,
		)
	)
		return null;
	const columns = strip.columns.map((c, i) => ({ blocks: [...c.blocks], share: shares[i] }));
	return layout.map((r, i) => (i === at ? { kind: "strip", columns } : r));
}

// -- What a Page sends -----------------------------------------------------------

/**
 * Rows off the wire, tidied: each Block once, where it is first, a strip with
 * one Block left is that Block alone, and shares add up to 1. What is no row
 * is left out.
 */
export function coerceRows(raw: unknown): Row[] {
	const seen = new Set<string>();
	const fresh = (ids: unknown): string[] =>
		(Array.isArray(ids) ? ids : []).filter(
			(id) => typeof id === "string" && id !== "" && !seen.has(id) && !!seen.add(id),
		);
	return (Array.isArray(raw) ? raw : []).flatMap((row): Row[] => {
		if (row?.kind === "block") return fresh([row.block]).map((block) => ({ kind: "block", block }));
		if (row?.kind !== "strip" || !Array.isArray(row.columns)) return [];
		const columns = (row.columns as (Partial<BlockColumn> | null)[])
			.filter((c) => typeof c?.share === "number" && c.share > 0)
			.map((c) => ({ blocks: fresh(c?.blocks), share: c?.share as number }))
			.filter((c) => c.blocks.length > 0);
		const total = columns.reduce((sum, c) => sum + c.share, 0);
		const one = rowOf(columns.map((c) => ({ ...c, share: c.share / total })));
		return one ? [one] : [];
	});
}

// -- Placing one Block -----------------------------------------------------------

/** `layout` with `block` taken out, by the strip rules. A row left empty is null, so positions keep. */
function takenOut(layout: readonly Row[], block: string): (Row | null)[] {
	return layout.map((row) => {
		if (row.kind === "block") return row.block === block ? null : row;
		if (!row.columns.some((c) => c.blocks.includes(block))) return row;
		return rowOf(withoutBlock(row.columns, block));
	});
}

const present = (rows: (Row | null)[]): Row[] => rows.filter((r): r is Row => r !== null);

/**
 * `layout` with `block` at `spot`, out of wherever it was. Null for a spot
 * that is not there, or that leaves every Block where it was.
 */
export function placed(layout: readonly Row[], block: string, spot: Spot): Row[] | null {
	const out = placedAt(layout, block, spot);
	return out && !sameBlocks(out, layout) ? out : null;
}

function placedAt(layout: readonly Row[], block: string, spot: Spot): Row[] | null {
	const alone: Row = { kind: "block", block };
	if (spot.kind === "gap") {
		if (spot.index < 0 || spot.index > layout.length) return null;
		const rows = takenOut(layout, block);
		rows.splice(spot.index, 0, alone);
		return present(rows);
	}
	if (spot.kind === "side") {
		if (spot.block === block) return null;
		const rows = takenOut(layout, block);
		const at = rows.findIndex((r) => r !== null && rowBlocks(r).includes(spot.block));
		const target = rows[at];
		if (!target) return null;
		if (target.kind === "block") {
			const pair = spot.side === "left" ? [block, target.block] : [target.block, block];
			rows[at] = { kind: "strip", columns: pair.map((id) => ({ blocks: [id], share: 0.5 })) };
		} else {
			const k = target.columns.findIndex((c) => c.blocks.includes(spot.block));
			const columns = withColumn(target.columns, spot.side === "left" ? k : k + 1, [block]);
			rows[at] = { kind: "strip", columns };
		}
		return present(rows);
	}
	return intoColumn(layout, block, spot.row, spot.column, spot.index);
}

/** `block` into column `column` of strip `key` at `index` as drawn, out of wherever it was. */
function intoColumn(
	layout: readonly Row[],
	block: string,
	key: string,
	column: number,
	index: number,
): Row[] | null {
	const at = layout.findIndex((r) => rowKey(r) === key);
	const strip = layout[at];
	if (strip?.kind !== "strip" || !strip.columns[column]) return null;
	// The strip's own columns with the Block out but none pruned yet, so a
	// column it empties going never shifts the one it lands in.
	const columns = strip.columns.map((c) => ({ ...c, blocks: [...c.blocks] }));
	const from = seatOf([strip], block);
	if (from) columns[from.column].blocks.splice(from.index, 1);
	const to = from && from.column === column && from.index < index ? index - 1 : index;
	const blocks = columns[column].blocks;
	blocks.splice(Math.max(0, Math.min(to, blocks.length)), 0, block);
	const rows = takenOut(layout, block);
	rows[at] = rowOf(pruned(columns));
	return present(rows);
}

// -- Keys -----------------------------------------------------------------------

/**
 * The rows with those holding `selected` moved one row up (`dir` -1) or
 * down, together. Null at the edge or for no selection.
 */
export function stepRows(
	layout: readonly Row[],
	selected: readonly string[],
	dir: -1 | 1,
): Row[] | null {
	const sel = new Set(selected);
	const picked = layout.filter((r) => rowBlocks(r).some((c) => sel.has(c)));
	if (picked.length === 0) return null;
	const first = layout.indexOf(picked[0]);
	const last = layout.indexOf(picked[picked.length - 1]);
	if (dir < 0 ? first === 0 : last === layout.length - 1) return null;
	const anchor = layout[dir < 0 ? first - 1 : last + 1];
	const rest = layout.filter((r) => !picked.includes(r));
	rest.splice(rest.indexOf(anchor) + (dir < 0 ? 0 : 1), 0, ...picked);
	return rest;
}

// -- What is drawn --------------------------------------------------------------

/** A column as it is drawn. */
export type DrawnColumn = BlockColumn & { key: string };

/** A row as it is drawn: the columns of a strip, or one with a Block alone. */
export type DrawnRow = {
	key: string;
	row: Row;
	/** It is drawn as a strip, also once only one Block is left in it. */
	strip: boolean;
	columns: DrawnColumn[];
};

/**
 * A key for each of `groups` of Blocks: the one of the group in `was` that most
 * of its Blocks come from, else a new one. So when the first Block of a row
 * goes, the row is still the same, and the others in it are not drawn anew.
 */
function keptKeys(
	was: readonly { key: string; blocks: readonly string[] }[],
	groups: readonly (readonly string[])[],
): string[] {
	const from = new Map(was.flatMap((g) => g.blocks.map((b) => [b, g.key] as const)));
	const claims = groups.flatMap((blocks, at) => {
		const count = new Map<string, number>();
		for (const b of blocks) {
			const key = from.get(b);
			if (key !== undefined) count.set(key, (count.get(key) ?? 0) + 1);
		}
		return [...count].map(([key, n]) => ({ at, key, n }));
	});
	const keys = new Array<string | undefined>(groups.length);
	const taken = new Set<string>();
	for (const { at, key } of claims.sort((a, b) => b.n - a.n)) {
		if (keys[at] !== undefined || taken.has(key)) continue;
		keys[at] = key;
		taken.add(key);
	}
	const used = new Set(was.map((g) => g.key));
	return groups.map((blocks, at) => {
		let key = keys[at] ?? blocks[0];
		while (keys[at] === undefined && (used.has(key) || taken.has(key))) key += "+";
		taken.add(key);
		return key;
	});
}

/**
 * The rows to draw, each row and column with the key it had in `was`. A strip
 * with one Block left stays drawn as one, so that Block keeps its editor and
 * the caret in it.
 */
export function drawnRows(layout: readonly Row[], was: readonly DrawnRow[]): DrawnRow[] {
	const before = new Map(was.map((d) => [d.key, d]));
	const keys = keptKeys(
		was.map((d) => ({ key: d.key, blocks: rowBlocks(d.row) })),
		layout.map(rowBlocks),
	);
	return layout.map((row, i) => {
		const key = keys[i];
		const old = before.get(key);
		const columns = row.kind === "strip" ? row.columns : [{ blocks: [row.block], share: 1 }];
		const names = keptKeys(
			old?.columns ?? [],
			columns.map((c) => c.blocks),
		);
		return {
			key,
			row,
			strip: row.kind === "strip" || !!old?.strip,
			columns: columns.map((c, k) => ({ ...c, key: names[k] })),
		};
	});
}
