// Dragging a Block by its grip: within its Page, or into a Cell in the sidebar.
//
// A pointer drag, as the grip is also the button that opens the Block's menu:
// a press that never travels past the kit's `CLICK_SLOP` is that click. Once it
// travels, every move reads what is under the pointer, so the drag reaches the
// sidebar with no drop handlers there.
//
// What it aims at (`aimAt`):
//
//   a Cell in the sidebar (`CELL_ATTR`)   the end of that Cell. Its own Page
//                                         refuses, its own row takes nothing
//   its own Page                          a spot in it (`spotIn`), read off the
//                                         rows as drawn
//
// Another open Page takes nothing: a Block gets there through the sidebar.
//
// A spot that changes no Block's place (`placed`, ./model.ts) draws no mark and
// sends nothing. There is one drag at most, kept here outside React
// (`useDragMark`, `useDragged`, `useSidebarAim`), so the Page and the sidebar
// each draw their part of it. Escape drops it.
//
// Under the pointer rides the chip that all drags show (../../drag/chip.ts). A
// native drag hands it to the browser as its image, this one carries it itself.
//
// Held near the edge of what scrolls, it scrolls that (../../drag/autoscroll.ts)
// and aims again, so the mark stays under the pointer while the rows move.
//
// ## Where in a Page
//
// Against the rows it draws (`LAYOUT_ROW`), top to bottom:
//
//   between rows, above or under them     the gap there
//   a Block alone                         its left or right quarter: beside
//                                         it; its top or bottom half: the
//                                         gap above or under
//   a strip's top or bottom edge          the gap above or under it
//   a Block in a strip                    its left or right quarter: a new
//                                         column that side; its top or
//                                         bottom half: above or under it in
//                                         its column
//   a strip's column under its Blocks     the column's end

import { CLICK_SLOP } from "@nustackdev/ui-kit";
import type * as React from "react";
import { useMemo, useSyncExternalStore } from "react";
import { CELL_ATTR } from "../../core/addPage";
import type { Row } from "../../core/wire";
import { dragScroll } from "../../drag/autoscroll";
import { CHIP_GRAB, dragChipOf } from "../../drag/chip";
import { placed, rowKey, type Side, type Spot, seatOf } from "./model";

/** On each row that is drawn: its key, its first Block. A Block alone carries it itself. */
export const LAYOUT_ROW = "data-layout-row";
/** On each column of a strip: its index. */
export const LAYOUT_COLUMN = "data-layout-column";

/** The share of a Block's width, either side, that drops beside it. */
export const SIDE_BAND = 1 / 4;
/** How far in from a strip's top or bottom, px, a drop is the gap there. */
export const STRIP_EDGE = 8;

/** What the chip under a dragged Block says. */
export const BLOCK_CHIP = "Block";

/** Why the Page it is on takes no Block in the sidebar. */
export const ALREADY_HERE = "Already on this page";

// -- Geometry (pure) ----------------------------------------------------------

type Box = { left: number; top: number; width: number; height: number };

/** The gap `y` falls in among `boxes` (top to bottom): before the first whose middle is under it. */
export function gapAt(boxes: readonly Box[], y: number): number {
	const i = boxes.findIndex((b) => b.height > 0 && y < b.top + b.height / 2);
	return i < 0 ? boxes.length : i;
}

/** Where on `box` a point is: a side quarter, else its top or bottom half. */
export function zoneAt(box: Box, x: number, y: number): Side | "top" | "bottom" {
	if (box.width > 0) {
		const fx = (x - box.left) / box.width;
		if (fx < SIDE_BAND) return "left";
		if (fx > 1 - SIDE_BAND) return "right";
	}
	return y < box.top + box.height / 2 ? "top" : "bottom";
}

const within = (b: Box, y: number) => b.height > 0 && y >= b.top && y < b.top + b.height;

// -- Reading the Page under the pointer ---------------------------------------

const boxOf = (el: Element): Box => el.getBoundingClientRect();

/** The Block's box in its row, without the gutters. */
const bodyOf = (block: Element) => boxOf(block.querySelector("[data-block-body]") ?? block);

/** The spot in strip `strip` (row `at`) a point picks. */
function stripSpot(strip: HTMLElement, at: number, x: number, y: number): Spot {
	const box = boxOf(strip);
	if (y - box.top < STRIP_EDGE) return { kind: "gap", index: at };
	if (box.top + box.height - y < STRIP_EDGE) return { kind: "gap", index: at + 1 };
	const row = strip.getAttribute(LAYOUT_ROW) ?? "";
	const columns = [...strip.querySelectorAll<HTMLElement>(`[${LAYOUT_COLUMN}]`)];
	// The column under the point. On touch they are on top of each other.
	const off = (from: number, size: number, p: number) => Math.max(from - p, p - from - size, 0);
	const far = columns.map(boxOf).map((b) => off(b.left, b.width, x) + off(b.top, b.height, y));
	const col = columns[far.indexOf(Math.min(...far))];
	const column = Number(col?.getAttribute(LAYOUT_COLUMN) ?? 0);
	const blocks = col ? [...col.querySelectorAll<HTMLElement>("[data-block]")] : [];
	const boxes = blocks.map(boxOf);
	const hit = boxes.findIndex((b) => within(b, y));
	if (hit < 0) return { kind: "column", row, column, index: gapAt(boxes, y) };
	const zone = zoneAt(bodyOf(blocks[hit]), x, y);
	if (zone === "left" || zone === "right") {
		return { kind: "side", block: blocks[hit].dataset.block ?? "", side: zone };
	}
	return { kind: "column", row, column, index: zone === "top" ? hit : hit + 1 };
}

/** The spot a point picks in the Page drawn at `root`, whose rows are `layout`. */
export function spotIn(root: Element, layout: readonly Row[], x: number, y: number): Spot {
	const rows = [...root.querySelectorAll<HTMLElement>(`[${LAYOUT_ROW}]`)];
	// Of many rows only those near the view are drawn.
	const first = layout.findIndex((r) => rowKey(r) === rows[0]?.getAttribute(LAYOUT_ROW));
	const boxes = rows.map(boxOf);
	const nr = boxes.findIndex((b) => within(b, y));
	if (nr < 0) return { kind: "gap", index: Math.max(first, 0) + gapAt(boxes, y) };
	const el = rows[nr];
	const at = first + nr;
	if (!el.hasAttribute("data-block")) return stripSpot(el, at, x, y);
	const zone = zoneAt(bodyOf(el), x, y);
	if (zone === "left" || zone === "right") {
		return { kind: "side", block: el.dataset.block ?? "", side: zone };
	}
	return { kind: "gap", index: zone === "top" ? at : at + 1 };
}

// -- What a drag shows (pure) -------------------------------------------------

/** How a Page marks a drop: a line on a Block, above a strip (by its key), or under the last row. */
export type Mark =
	| { kind: "above" | "below"; block: string }
	| { kind: Side; block: string; hint: string }
	| { kind: "strip"; row: string }
	| { kind: "end" };

/** What a hint beside a Block says. */
export const SIDE_BY_SIDE = "Side by side";
export const NEW_COLUMN = "New column";

/** The mark `spot` draws on the Page whose rows are `layout`. */
export function markOf(spot: Spot, layout: readonly Row[]): Mark {
	if (spot.kind === "gap") {
		const row = layout[spot.index];
		if (!row) return { kind: "end" };
		return row.kind === "block"
			? { kind: "above", block: row.block }
			: { kind: "strip", row: rowKey(row) };
	}
	if (spot.kind === "side") {
		const seat = seatOf(layout, spot.block);
		const hint = seat?.row.kind === "strip" ? NEW_COLUMN : SIDE_BY_SIDE;
		return { kind: spot.side, block: spot.block, hint };
	}
	const strip = layout.find((r) => rowKey(r) === spot.row);
	const blocks = strip?.kind === "strip" ? (strip.columns[spot.column]?.blocks ?? []) : [];
	return spot.index < blocks.length
		? { kind: "above", block: blocks[spot.index] }
		: { kind: "below", block: blocks[blocks.length - 1] };
}

// -- The drag in flight -------------------------------------------------------

/** What is dragged: a Block, off its grip, and the Cell of the Page it is on. */
export type Source = { page: string; block: string };

/** A Cell in the sidebar that a Block is over, and why it doesn't take it, null when it does. */
export type SidebarAim = { into: string; refused: string | null };

/** Where a drag is aimed: a spot on its Page, with the rows a drop there makes, or a Cell in the sidebar. */
export type Aim = { spot: Spot; mark: Mark; rows: Row[] } | SidebarAim;

type Now = { source: Source; aim: Aim | null };

let now: Now | null = null;
const listeners = new Set<() => void>();

function set(next: Now | null): void {
	now = next;
	for (const l of listeners) l();
}

function subscribe(l: () => void): () => void {
	listeners.add(l);
	return () => listeners.delete(l);
}

/** A part of the drag in flight, the same object until it says something else. */
function useDrag<T>(read: (drag: Now) => T | null): T | null {
	const key = useSyncExternalStore(subscribe, () => JSON.stringify(now && read(now)));
	return useMemo(() => JSON.parse(key) as T | null, [key]);
}

/** The drag in flight, null for none. For tests and handlers. */
export function dragNow(): Now | null {
	return now;
}

/** The Block that is dragged, null for none. */
export function useDragged(): string | null {
	return useDrag((d) => d.source.block);
}

/** The mark that a drop on the Page of Cell `page` draws, null for none. */
export function useDragMark(page: string): Mark | null {
	return useDrag((d) => (d.source.page === page && d.aim && "mark" in d.aim ? d.aim.mark : null));
}

/** The Cell in the sidebar that a Block is over, null for none. */
export function useSidebarAim(): SidebarAim | null {
	return useDrag((d) => (d.aim && "into" in d.aim ? d.aim : null));
}

/** What a drag needs of the Page it starts on. */
export type DragFrom = {
	/** The element of the Page. */
	root: Element | null;
	/** Its rows as they are now: what a drop is worked out on. */
	layout: () => readonly Row[];
	/** A Block can leave it for another Cell. */
	moves: boolean;
	/** The rows after a drop on it. */
	onArrange: (rows: Row[]) => void;
	/** A drop on a Cell in the sidebar. */
	onMove: (into: string) => void;
	/** The drag began (past the slop). */
	onStart: () => void;
	/** The press never travelled: a click. */
	onClick: () => void;
};

/** Where a drag of `source` at (`x`, `y`) is aimed, null for nowhere. */
export function aimAt(
	source: Source,
	from: Pick<DragFrom, "root" | "layout" | "moves">,
	x: number,
	y: number,
): Aim | null {
	const el = document.elementFromPoint(x, y);
	const into = el?.closest(`[${CELL_ATTR}]`)?.getAttribute(CELL_ATTR);
	if (into) {
		if (!from.moves || into === source.block) return null;
		return { into, refused: into === source.page ? ALREADY_HERE : null };
	}
	if (!el || !from.root?.contains(el)) return null;
	const layout = from.layout();
	const spot = spotIn(from.root, layout, x, y);
	const rows = placed(layout, source.block, spot);
	return rows && { spot, mark: markOf(spot, layout), rows };
}

/**
 * Start a drag of `source` from a press on its grip. Past the slop it is a
 * drag: it aims on every move, and does the drop its aim holds on release.
 * Short of it, `onClick`.
 */
export function startDrag(e: React.PointerEvent, source: Source, from: DragFrom): void {
	if (e.button !== 0) return;
	e.preventDefault();
	(e.target as HTMLElement).setPointerCapture?.(e.pointerId);
	const x0 = e.clientX;
	const y0 = e.clientY;
	const body = document.body.style;
	const prevCursor = body.cursor;
	let on = false;
	let chip: HTMLElement | null = null;
	let last = { x: x0, y: y0 };
	const scroll = dragScroll();

	const aim = () => {
		const next = aimAt(source, from, last.x, last.y);
		if (JSON.stringify(now?.aim) !== JSON.stringify(next)) set({ source, aim: next });
	};
	const move = (ev: PointerEvent) => {
		if (!on) {
			if (Math.abs(ev.clientX - x0) < CLICK_SLOP && Math.abs(ev.clientY - y0) < CLICK_SLOP) return;
			on = true;
			body.cursor = "grabbing";
			set({ source, aim: null });
			chip = dragChipOf(null, BLOCK_CHIP);
			// Over all that stacks above the page.
			chip.style.zIndex = "50";
			document.body.append(chip);
			from.onStart();
		}
		last = { x: ev.clientX, y: ev.clientY };
		if (chip) {
			chip.style.left = `${last.x - CHIP_GRAB}px`;
			chip.style.top = `${last.y - CHIP_GRAB}px`;
		}
		aim();
		scroll.to(last.x, last.y);
	};
	const rescan = () => {
		if (on) aim();
	};
	const stop = () => {
		window.removeEventListener("pointermove", move);
		window.removeEventListener("pointerup", up);
		window.removeEventListener("pointercancel", up);
		window.removeEventListener("keydown", key, true);
		document.removeEventListener("scroll", rescan, true);
		scroll.stop();
		body.cursor = prevCursor;
		chip?.remove();
	};
	const up = (ev: PointerEvent) => {
		stop();
		if (!on) {
			if (ev.type === "pointerup") from.onClick();
			return;
		}
		const to = ev.type === "pointerup" ? now?.aim : null;
		set(null);
		if (!to) return;
		if ("rows" in to) from.onArrange(to.rows);
		else if (!to.refused) from.onMove(to.into);
	};
	const key = (ev: KeyboardEvent) => {
		if (ev.key !== "Escape" || !on) return;
		ev.preventDefault();
		ev.stopPropagation();
		stop();
		set(null);
	};
	window.addEventListener("pointermove", move);
	window.addEventListener("pointerup", up);
	window.addEventListener("pointercancel", up);
	window.addEventListener("keydown", key, true);
	document.addEventListener("scroll", rescan, true);
}
