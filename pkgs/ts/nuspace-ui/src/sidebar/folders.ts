// The state of the desk folders and their pure parts: what is folded, the rows
// a folder draws, which row is selected, and where a drop on a row lands.
// ./DeskFolders.tsx draws them.
//
// A folder, a strip and a column of some panes fold. What is folded is of this
// browser, and here in one store because the body's one tab stop (./focus.ts)
// has to know which rows are drawn.
//
// Rows, top to bottom, the items of the desk in order:
//
//   a Cell alone   one row
//   a strip        a `Strip` row, then one step in, per column: the row of its
//                  pane, or a `Column` row for some, with its panes one more
//                  step in
//
// A pane is named by the Cell it shows: a strip shows each once.
//
// Drops, by the band of the row that the pointer is in (./drag.ts `bandAt`, its
// edges only once it has rested there), as a `Target` (../desk/dnd.ts):
//
//   a Cell alone       before, after: between items there. Middle: beside it,
//                      on the side of the pointer's half of the row
//   Strip              before: between items there. Middle: a new last column.
//                      After: a new first column, folded between items after it
//   a pane, alone in   before, after: a new column there. Middle: under that
//   its column         pane
//   Column             before: a new column there. Middle: at its bottom.
//                      After: at its top, folded a new column after it
//   a pane of some     before: above it. Middle, after: under it, but after the
//                      last one a new column
//   a folder title     the end of the desk
//
// The indent of the line says which: at the folder's rows between items, one
// step in for a new column, two for a pane in one. The middle rings the row.

import { readStored, writeStored } from "@nustackdev/ui-kit";
import { useSyncExternalStore } from "react";
import type { Desk, Item, Links } from "../core/wire";
import type { Target } from "../desk/dnd";
import { locate, type Side, shown } from "../desk/model";
import type { DropEdge } from "./drag";

/** A folder title's fold key. */
export const folderKey = (desk: string) => `desk:${desk}`;

/** The key of an empty desk's one row, "Add or drop a page". */
export const emptyKey = (desk: string) => `desk:${desk}:add`;

/** An item row's key, also a strip row's fold key. Never a tree row's (the id of a Cell). */
export const itemKey = (desk: string, item: string) => `desk:${desk}:item:${item}`;

/** A `Column` group's row key, also its fold key. */
export const columnKey = (desk: string, item: string, column: number) =>
	`${itemKey(desk, item)}:column:${column}`;

/** A pane row's key. */
export const paneKey = (desk: string, item: string, cell: string) =>
	`${itemKey(desk, item)}:pane:${cell}`;

/** The title every strip row has. */
export const STRIP_TITLE = "Strip";

/** The title every column group has. */
export const COLUMN_TITLE = "Column";

// -- Folds --------------------------------------------------------------------

const FOLDS_KEY = "nuspace.sidebar.desks.folded";

let folds: Set<string> | null = null;
const readers = new Set<() => void>();

function loadFolds(): Set<string> {
	if (folds) return folds;
	try {
		const raw = JSON.parse(readStored(FOLDS_KEY) ?? "[]");
		folds = new Set(Array.isArray(raw) ? raw.filter((k) => typeof k === "string") : []);
	} catch {
		folds = new Set();
	}
	return folds;
}

function subscribe(cb: () => void): () => void {
	readers.add(cb);
	return () => readers.delete(cb);
}

/** The folded folders, strips and column groups, by key. */
export function useFolds(): Set<string> {
	return useSyncExternalStore(subscribe, loadFolds, loadFolds);
}

/** Fold or unfold a folder, a strip or a column group. */
export function setFolded(key: string, folded: boolean): void {
	const now = loadFolds();
	if (now.has(key) === folded) return;
	const next = new Set(now);
	if (folded) next.add(key);
	else next.delete(key);
	folds = next;
	writeStored(FOLDS_KEY, JSON.stringify([...next]));
	for (const fn of [...readers]) fn();
}

/** Forget what is folded, as another browser does. For tests. */
export function resetFolders(): void {
	folds = null;
}

// -- Rows ---------------------------------------------------------------------

export type FolderRow =
	| { kind: "cell"; key: string; item: string; index: number; links: Links }
	| { kind: "strip"; key: string; item: string; index: number; open: boolean; columns: number }
	| {
			kind: "column";
			key: string;
			item: string;
			column: number;
			open: boolean;
			/** The cells the column shows, top to bottom. */
			cells: string[];
	  }
	| {
			kind: "pane";
			key: string;
			item: string;
			/** The cell the pane shows: what names it. */
			cell: string;
			links: Links;
			column: number;
			/** In a column group, two steps in; else one. */
			grouped: boolean;
			/** The last pane of its group. */
			last: boolean;
	  };

/** The row a folder row sits under: a pane's column group or strip, a column's strip. */
function parentKey(desk: string, row: FolderRow): string | null {
	if (row.kind === "column") return itemKey(desk, row.item);
	if (row.kind === "pane") {
		return row.grouped ? columnKey(desk, row.item, row.column) : itemKey(desk, row.item);
	}
	return null;
}

/**
 * What Left or Right does on a folder row, as on a row of the tree. On a
 * strip or column: Right unfolds a folded one and steps into an open one's
 * first row; Left folds an open one and climbs to the parent of a folded
 * one. On a Cell alone or pane: Left climbs to the parent, Right does nothing.
 * `next` is the row drawn under it.
 */
export function arrowMove(
	desk: string,
	row: FolderRow,
	arrow: "ArrowLeft" | "ArrowRight",
	next: FolderRow | undefined,
): { fold: true } | { focus: string } | null {
	const parent = parentKey(desk, row);
	const climb = parent ? { focus: parent } : null;
	if (row.kind === "strip" || row.kind === "column") {
		if (arrow === "ArrowRight") {
			if (!row.open) return { fold: true };
			return next ? { focus: next.key } : null;
		}
		return row.open ? { fold: true } : climb;
	}
	return arrow === "ArrowLeft" ? climb : null;
}

/** The rows desk `id` draws, top to bottom, given what is folded. */
export function folderRows(id: string, desk: Desk, folded: ReadonlySet<string>): FolderRow[] {
	const out: FolderRow[] = [];
	desk.items.forEach((item, index) => {
		const key = itemKey(id, item.id);
		if (item.kind === "cell") {
			out.push({ kind: "cell", key, item: item.id, index, links: item });
			return;
		}
		const open = !folded.has(key);
		out.push({ kind: "strip", key, item: item.id, index, open, columns: item.columns.length });
		if (!open) return;
		item.columns.forEach((col, c) => {
			const pane = (links: Links, grouped: boolean, last: boolean): FolderRow => {
				const cell = shown(links).cell;
				const k = paneKey(id, item.id, cell);
				return { kind: "pane", key: k, item: item.id, cell, links, column: c, grouped, last };
			};
			if (col.panes.length < 2) {
				for (const p of col.panes) out.push(pane(p, false, true));
				return;
			}
			const ck = columnKey(id, item.id, c);
			const colOpen = !folded.has(ck);
			const cells = col.panes.map((p) => shown(p).cell);
			out.push({ kind: "column", key: ck, item: item.id, column: c, open: colOpen, cells });
			if (!colOpen) return;
			col.panes.forEach((p, i) => {
				out.push(pane(p, true, i === col.panes.length - 1));
			});
		});
	});
	return out;
}

/** The depth a row is drawn at. */
export function rowDepth(row: FolderRow): number {
	if (row.kind === "cell" || row.kind === "strip") return 0;
	if (row.kind === "column") return 1;
	return row.grouped ? 2 : 1;
}

// -- Selection ----------------------------------------------------------------

/**
 * The row of what the stage shows, on desk `desk`: a Cell alone's row; in a
 * strip, the focused pane's row, or while that row is folded away, the
 * nearest row above it still drawn (its `Column` group, else the strip).
 */
export function selectedKey(
	desk: string,
	item: Item,
	focus: string,
	folded: ReadonlySet<string>,
): string {
	const key = itemKey(desk, item.id);
	if (item.kind === "cell" || folded.has(key)) return key;
	const at = locate(item, focus);
	if (!at) return key;
	const col = item.columns[at.column];
	if (col.panes.length > 1 && folded.has(columnKey(desk, item.id, at.column))) {
		return columnKey(desk, item.id, at.column);
	}
	return paneKey(desk, item.id, focus);
}

// -- Drops --------------------------------------------------------------------

/** How a drop shows: a ring on the row, or the line before or after it at a depth. */
export type Mark = { ring: true } | { ring: false; edge: "before" | "after"; depth: number };

/** Where a drop on a row lands, and how it shows. */
export type Aim = { target: Target; mark: Mark };

const ring: Mark = { ring: true };
const line = (edge: "before" | "after", depth: number): Mark => ({ ring: false, edge, depth });

/**
 * Where a drop on `row` of desk `desk` at `band` lands. `side` is the
 * pointer's half of the row, for a drop onto a Cell alone.
 */
export function rowAim(desk: string, row: FolderRow, band: DropEdge, side: Side): Aim {
	const strip = (drop: Extract<Target, { kind: "strip" }>["drop"], mark: Mark): Aim => ({
		target: { kind: "strip", desk, item: row.item, drop },
		mark,
	});
	if (row.kind === "cell" || (row.kind === "strip" && (band === "before" || !row.open))) {
		if (band === "before") {
			return { target: { kind: "between", desk, index: row.index }, mark: line("before", 0) };
		}
		if (band === "after") {
			return { target: { kind: "between", desk, index: row.index + 1 }, mark: line("after", 0) };
		}
		if (row.kind === "cell") {
			return { target: { kind: "onto", desk, item: row.item, edge: side }, mark: ring };
		}
	}
	if (row.kind === "strip") {
		if (band === "into") return strip({ at: row.columns }, ring);
		return strip({ at: 0 }, line("after", 1));
	}
	if (row.kind === "column") {
		if (band === "before") return strip({ at: row.column }, line("before", 1));
		if (band === "into") return strip({ column: row.column }, ring);
		return row.open && row.cells[0]
			? strip({ cell: row.cells[0], edge: "top" }, line("after", 2))
			: strip({ at: row.column + 1 }, line("after", 1));
	}
	if (row.kind === "pane") {
		if (!row.grouped) {
			if (band === "before") return strip({ at: row.column }, line("before", 1));
			if (band === "after") return strip({ at: row.column + 1 }, line("after", 1));
			return strip({ cell: row.cell, edge: "bottom" }, ring);
		}
		if (band === "before") return strip({ cell: row.cell, edge: "top" }, line("before", 2));
		if (band === "after" && row.last) return strip({ at: row.column + 1 }, line("after", 1));
		return strip({ cell: row.cell, edge: "bottom" }, band === "after" ? line("after", 2) : ring);
	}
	return strip({ at: 0 }, ring);
}

/** A drop on a folder title: the end of the desk. */
export function titleTarget(desk: string): Target {
	return { kind: "end", desk };
}
