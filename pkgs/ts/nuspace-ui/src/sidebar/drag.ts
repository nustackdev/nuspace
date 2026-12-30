// Drag and drop in the tree: reorder, put inside another, move to the top,
// all as one `cell.move`.
//
// Native HTML5 drag and drop: the browser owns the threshold that tells a
// drag from a click, so a row stays an ordinary link until it is dragged.
//
// ## The drop language
//
// A light Afterglow wash in a 1.5px Afterglow line, saying what the drop does.
// It is one of two marks (./DropMarks.tsx):
//
//   the line    a drop between rows draws the accent line on the gap, from
//               the depth the row will land at, saying what happens on its
//               end ("Move here")
//   the ring    a drop into a row washes the row and says it at its end
//               ("Move inside")
//
// A hint never names a Cell: a row is narrow and names run long. The wash
// already shows where.
//
// A drop that is refused is a ring too, neutral and dashed, saying why, and is
// not offered. A drop that changes nothing shows nothing.
//
// ## Where a drop lands
//
// Read off the pointer against the row under it. A row the pointer has just
// reached is all middle: a drag sweeping over rows only rings them, and
// nothing reorders. Once it has rested on the row for `SETTLE_MS`
// (`useSettle`), the row's edges reorder (`bandAt`):
//
//   top 20%      before the row, the line above it
//   middle 60%   into the row, as its last child
//   bottom 20%   after the row, the line under it
//   below rows   the top level, last, at once
//
// Crossing from one row's edge to the next row's facing edge is the same
// gap: the line holds, with no new wait (`edgeHolds`).
//
// Between two rows of different depth the pointer's sideways travel since
// the drag began picks the depth (`seamTarget`): left by an indent step goes
// one level out, as far as the row under the gap allows. Unmoved, a drop
// before a row is its sibling, a drop after it is its sibling too, or its
// first child when it is open with children showing.
//
// No mark moves a row: the rows stay where they are drawn, so the bands are
// the row's own, exactly. The 1px gap between rows, "Show more", and anything
// else over no row keeps the aim (`rowAt`).
//
// ## What is dragged
//
// One Cell, by whatever shows it: its row here, a row of a desk, the header of
// its Viewer, its window in the tray. It moves in the space, and where it is on
// the screen stays as it is.
//
// ## What is not offered
//
// A row never lands in its own subtree, itself included. One that is `fixed`
// (./tree.ts) moves nowhere in the tree, and nothing lands in it. It is dragged
// all the same, as any Cell can go on a desk. Nor is a whole strip one Cell. The
// server holds the rules, this only keeps from asking.
//
// ## Where a branch has more than it shows
//
// Last is last of all children, so a drop after the last one that shows goes
// after those that don't, and the row leaves the view. The line says so: "Move
// to the end".

import type { Props } from "@nustackdev/ui-core";
import type * as React from "react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { emitSidebar, ROOT } from "../core/wire";
import { type Does, dropSays, linkOfDrag, type Target } from "../desk/dnd";
import { dragSource, type Payload, useDragging } from "../drag/payload";
import { branch, type CellRow, listed, type TreeRow } from "./tree";

export type DropEdge = "before" | "after" | "into";

/**
 * Where the dragged row would land. `key` "" is below the rows. `sibling`:
 * after the row as its sibling, even when it is open with children showing.
 */
export type DropTarget = { key: string; edge: DropEdge; sibling?: boolean };

/** What a drop does: the fields of `cell.move`, but for the Cell. */
export type Move = { into: string; before: string };

// -- What a drop says ---------------------------------------------------------

/** The glyph a hint leads with. */
export type HintIcon = Does | "inside" | "refused";

/** What a drop mark says: a label and its glyph. */
export type Hint = { label: string; icon: HintIcon };

/** What a drop on a desk says. */
export function deskHint(payload: Payload | null, target: Target): Hint {
	const { does, label } = dropSays(payload, target);
	return { label, icon: does };
}

/** Into a row of the dragged row's own subtree. */
const INTO_ITSELF: Hint = { label: "Can't move into itself", icon: "refused" };

/** Into a row that is `fixed`. */
const INTO_FIXED: Hint = { label: "Can't move in here", icon: "refused" };

/** One that is `fixed`, anywhere. */
const STAYS: Hint = { label: "Can't be moved here", icon: "refused" };

/** Several Cells at once. */
const NO_STRIP: Hint = { label: "Can't move a strip in here", icon: "refused" };

/** What a move out of `from` says, "" when that isn't known. No names: the mark shows which. */
export function moveHint(props: Props, from: string, target: DropTarget, move: Move): Hint {
	if (target.edge !== "into" && !move.before && branch(props, move.into)?.more)
		return { label: "Move to the end", icon: "move" };
	if (move.into === from) return { label: "Move here", icon: "move" };
	if (move.into === ROOT) return { label: "Move to top level", icon: "move" };
	return { label: "Move inside", icon: "inside" };
}

/** What a Block over a Page's row says, `refused` why it can't go there. */
export function blockHint(refused: string | null): Hint {
	return refused ? { label: refused, icon: "refused" } : { label: "Move here", icon: "move" };
}

// -- The row under the pointer -----------------------------------------------

/** On each drop row's box: the id of its Cell, or its key on a desk. */
export const DROP_ROW = "data-drop-row";

/** On the space under the last row of the tree or a desk. */
export const DROP_TAIL = "data-drop-tail";

/** One indent step of the tree, px: `sidebarIndent`'s 1.25rem. */
const INDENT_PX = 20;

/** The band a pointer `y` px down a row `height` px tall is in: 20 / 60 / 20. */
export function bandAt(y: number, height: number): DropEdge {
	const f = y / height;
	if (f < 0.2) return "before";
	if (f > 0.8) return "after";
	return "into";
}

/** How long the pointer rests on a row before its edges reorder, ms. */
export const SETTLE_MS = 300;

/**
 * Whether the pointer has rested on a row long enough for its edges to
 * reorder. `settled(key)` is asked on every dragover (which the browser
 * fires while the pointer is still too): a new row starts its wait, the same
 * row tells whether it is over. `reset` forgets the row, so coming back to it
 * waits again.
 */
export function useSettle(): { settled: (key: string) => boolean; reset: () => void } {
	const on = useRef<{ key: string; since: number } | null>(null);
	const settled = useCallback((key: string) => {
		const now = Date.now();
		if (on.current?.key !== key) {
			on.current = { key, since: now };
			return false;
		}
		return now - on.current.since >= SETTLE_MS;
	}, []);
	const reset = useCallback(() => {
		on.current = null;
	}, []);
	return { settled, reset };
}

/**
 * The band a drag uses on row `index`: its edge only once `rested`, or while
 * the line already drawn is on the gap that edge names (`gap`, under the
 * rows as `index` counts them), so crossing a gap keeps it. Else the middle.
 */
export function edgeHolds(
	band: DropEdge,
	index: number,
	rested: boolean,
	gap: number | null,
): DropEdge {
	if (band === "into" || rested) return band;
	return gap === (band === "before" ? index : index + 1) ? band : "into";
}

/**
 * The drop row (`DROP_ROW`) in `within` a drag event is over, as drawn, and
 * the pointer's `y` down it. Null over no row: the aim holds.
 */
export function rowAt(
	e: Pick<React.DragEvent, "target" | "clientY">,
	within: Element,
): { id: string | null; y: number; height: number } | null {
	const own = (e.target as Element | null)?.closest?.<HTMLElement>(`[${DROP_ROW}]`) ?? null;
	if (!own || !within.contains(own)) return null;
	const r = own.getBoundingClientRect();
	return { id: own.getAttribute(DROP_ROW), y: e.clientY - r.top, height: r.height };
}

// -- The tree's drop (pure) ---------------------------------------------------

/**
 * Where a drop in gap `gap` (before row `gap`; `rows.length` is under the
 * last) lands, at depth `want` as near as the gap allows, and the depth it
 * draws at. The gap allows from the row under it's depth (the top for none)
 * to the row over it's; under an open row with children showing, only its
 * first child's.
 */
export function seamTarget(
	rows: CellRow[],
	gap: number,
	want: number,
): { target: DropTarget; depth: number } {
	const above = rows[gap - 1];
	const below = rows[gap];
	if (!above) {
		return below
			? { target: { key: below.id, edge: "before" }, depth: below.depth }
			: { target: { key: "", edge: "after" }, depth: 0 };
	}
	if (below && below.parent === above.id) {
		return { target: { key: above.id, edge: "after" }, depth: below.depth };
	}
	const min = below ? below.depth : 0;
	const depth = Math.max(min, Math.min(above.depth, Number.isFinite(want) ? want : above.depth));
	if (depth === above.depth) {
		return { target: { key: above.id, edge: "after", sibling: true }, depth };
	}
	if (below && depth === below.depth) {
		return { target: { key: below.id, edge: "before" }, depth };
	}
	// Out of the row over the gap: after its ancestor at that depth.
	let at = above;
	while (at.depth > depth) {
		const up = rows.find((r) => r.id === at.parent);
		if (!up) break;
		at = up;
	}
	return { target: { key: at.id, edge: "after", sibling: true }, depth };
}

/** Where a drop on `target`, whose row is `row`, puts `id`. Null when it would not move. */
export function dropMove(
	props: Props,
	id: string,
	target: DropTarget,
	row: CellRow | undefined,
): Move | null {
	const childrenOf = (cell: string) => branch(props, cell)?.cells ?? [];
	let into: string;
	let before = "";
	if (!row) into = ROOT;
	else if (target.edge === "into") into = row.id;
	else if (target.edge === "after" && row.open && !target.sibling) {
		into = row.id;
		before = childrenOf(into)[0] ?? "";
	} else {
		into = row.parent ?? ROOT;
		const siblings = childrenOf(into);
		const at = siblings.indexOf(row.id);
		before = target.edge === "before" ? row.id : (siblings[at + 1] ?? "");
	}
	const held = childrenOf(into);
	const at = held.indexOf(id);
	// The one after it now. Not known for the last that shows, while there are more.
	const next = held[at + 1] ?? (branch(props, into)?.more ? null : "");
	return before === id || (at >= 0 && before === next) ? null : { into, before };
}

/** Whether the row of `id` is that of `cell`, or below it. */
export function isUnder(rows: CellRow[], id: string, cell: string): boolean {
	let at: string | null = id;
	while (at !== null && at !== cell) at = rows.find((r) => r.id === at)?.parent ?? null;
	return at === cell;
}

// -- The tree's drag ----------------------------------------------------------

/** How an aim shows: a ring on the row `ring`, or the line on gap `gap`, at an edge of the row `line`, from `depth`. */
export type TreeMark =
	| { ring: string }
	| { gap: number; line: string; edge: "before" | "after"; depth: number };

/** Where a drag in the tree is aimed: how that shows, what it says, and the move, null for a drop that is refused. */
export type TreeAim = { mark: TreeMark; hint: Hint; move: Move | null };

const sameAim = (a: TreeAim | null, b: TreeAim | null) => JSON.stringify(a) === JSON.stringify(b);

export function useTreeDrag({
	cells: props,
	rows: all,
	unfold,
}: {
	cells: Props;
	rows: TreeRow[];
	unfold: (cell: string, open: boolean) => void;
}) {
	const rows = useMemo(() => all.filter((r): r is CellRow => "id" in r), [all]);
	const [dragged, setDragged] = useState<string | null>(null);
	const [aim, setAim] = useState<TreeAim | null>(null);
	// Where the drag began, sideways, or came over the rows: travel from it picks a gap's depth.
	const startX = useRef<number | null>(null);
	const { settled, reset } = useSettle();
	const payload = useDragging();
	/** The Cell that is dragged, "" for a whole strip. */
	const cell = payload && (linkOfDrag(payload)?.cell ?? "");
	/** Its row, if it has one. */
	const held = rows.find((r) => r.id === cell);

	const show = useCallback(
		(next: TreeAim | null) => setAim((was) => (sameAim(was, next) ? was : next)),
		[],
	);

	const end = useCallback(() => {
		startX.current = null;
		setDragged(null);
		setAim(null);
		reset();
	}, [reset]);

	useEffect(() => {
		document.addEventListener("dragend", end);
		document.addEventListener("drop", end);
		return () => {
			document.removeEventListener("dragend", end);
			document.removeEventListener("drop", end);
		};
	}, [end]);

	// Somebody took it out of the tree meanwhile: a row that is gone hears no dragend.
	const lost = dragged !== null && !rows.some((r) => r.id === dragged);
	useEffect(() => {
		if (lost) end();
	}, [lost, end]);

	/** The aim of a drop on `target`, drawn as `mark`, or null where it moves nothing. */
	const judge = (target: DropTarget, mark: TreeMark): TreeAim | null => {
		if (cell === null) return null;
		const refused = (hint: Hint) => ("ring" in mark ? { mark, hint, move: null } : null);
		if (!cell) return refused(NO_STRIP);
		if (target.key === cell) return null;
		if (held?.fixed || listed(props, cell)?.fixed) return refused(STAYS);
		if (isUnder(rows, target.key, cell)) return refused(INTO_ITSELF);
		const move = dropMove(
			props,
			cell,
			target,
			rows.find((r) => r.id === target.key),
		);
		if (!move) return null;
		if (rows.find((r) => r.id === move.into)?.fixed) return refused(INTO_FIXED);
		const from = held ? (held.parent ?? ROOT) : "";
		return { mark, hint: moveHint(props, from, target, move), move };
	};

	/** The aim of a drop in gap `gap`, at depth `want`. */
	const between = (gap: number, want: number): TreeAim | null => {
		const { target, depth } = seamTarget(rows, gap, want);
		const edge = target.edge === "before" ? "before" : "after";
		const line = rows[edge === "before" ? gap : gap - 1]?.id ?? "";
		return judge(target, { gap, line, edge, depth });
	};

	/** The aim of a drag event over the tree; the one there is over no row. */
	const aimAt = (e: React.DragEvent<HTMLElement>): TreeAim | null => {
		if ((e.target as Element).closest?.(`[${DROP_TAIL}]`)) return between(rows.length, 0);
		const hit = rowAt(e, e.currentTarget);
		const i = rows.findIndex((r) => r.id === hit?.id);
		const row = rows[i];
		if (!hit || !row) return aim;
		const gap = aim && "gap" in aim.mark ? aim.mark.gap : null;
		const band = edgeHolds(bandAt(hit.y, hit.height), i, settled(row.id), gap);
		if (band === "into") return judge({ key: row.id, edge: "into" }, { ring: row.id });
		const travel = Math.round((e.clientX - (startX.current ?? e.clientX)) / INDENT_PX);
		return between(band === "before" ? i : i + 1, row.depth + travel);
	};

	/** Drag handlers for one row: it drags, the tree around it takes the drop. */
	const rowProps = useCallback((cell: string) => {
		const source = dragSource(() => ({ kind: "link", link: { cell, params: {} } }));
		return {
			...source,
			onDragStart: (e: React.DragEvent) => {
				source.onDragStart(e);
				startX.current = e.clientX;
				setDragged(cell);
			},
		};
	}, []);

	/** Drop handlers around the rows, their gaps and the tail: leaving them drops the aim. */
	const zoneProps = {
		onDragOver: (e: React.DragEvent<HTMLElement>) => {
			if (cell === null) return;
			startX.current ??= e.clientX;
			const now = aimAt(e);
			show(now);
			if (!now?.move) return;
			e.preventDefault();
			e.dataTransfer.dropEffect = "move";
		},
		onDragLeave: (e: React.DragEvent<HTMLElement>) => {
			if (e.currentTarget.contains(e.relatedTarget as Node | null)) return;
			show(null);
			reset();
		},
		onDrop: (e: React.DragEvent<HTMLElement>) => {
			if (!cell) return;
			const now = aimAt(e);
			end();
			if (!now?.move) return;
			e.preventDefault();
			const { into } = now.move;
			emitSidebar("cell.move", { cell, ...now.move });
			// So it is seen where it went.
			if (into !== ROOT && !rows.find((r) => r.id === into)?.open) unfold(into, true);
		},
	};

	return { dragged, aim, rowProps, zoneProps };
}
