// Drag and drop on the stage side: what a pane header's drag carries, and
// where a drag over the stage would land. The payloads, the targets and the
// one drop call are ./dnd.ts, shared with the sidebar.
//
// Native HTML5 drag and drop: the browser tells a drag from a click. A pane
// header drags as its row in the sidebar would (`SlotAt`):
//
//   in a strip      the pane (`writePane`: desk, item, plane)
//   a plane item    the item (`writeItem`: desk, item)
//   solo            the plane with the params it shows (`writePlane`)
//
// A tray's pane draws no pane header: its tray drags by its bar item, and in
// side by its window's header (../tray/TrayLayer.tsx), the plane with its
// tray's params.
//
// Every source writes what it is; what the drop does rests on where the
// plane is on screen (dnd `onScreen`): a plane on screen moves, one that is
// not opens.
//
// Where a drop lands is read off the pointer against what the stage shows
// (`StageView`) and what is under the pointer:
//
//   the stage's middle                "Open in full" (`CENTER_BAND` of the
//                                     stage each way, centered), on a solo
//                                     plane, a plane item and a strip
//   the empty desk                    the end of the desk
//   a pane's left / right quarter     a new column on that side
//   a pane's middle half              its top or bottom half: stacked there
//
// The same zones on every pane, all of it taken: in a strip a pane there; on
// a plane item onto it, the two become a strip (side by side or stacked); on
// a solo plane a new desk of the two (dnd `dropOnSolo`).
//
// Whether a target takes the drag is the drag table's (dnd `canDrop`).

import type * as React from "react";
import { paramsOf } from "../core/router";
import { dragChip } from "../design";
import { planeOfSlot } from "../slot/id";
import { endDrag, type Target, writeItem, writePane, writePlane } from "./dnd";
import type { Drop, Edge } from "./model";

/** Where a slot sits: solo, as a plane item, in a strip, or in a tray. */
export type SlotAt =
	| { kind: "solo" }
	| { kind: "plane"; desk: string; item: string }
	| { kind: "strip"; desk: string; item: string }
	| { kind: "tray" };

/** What the stage shows, as a drop target: an empty desk, a plane item or a strip. */
export type StageView =
	/** A solo plane: a drop on its edge makes a new desk of the two (`dropOnSolo`). */
	| { kind: "solo"; plane: string }
	| { kind: "desk"; desk: string }
	| { kind: "plane"; desk: string; item: string }
	| { kind: "strip"; desk: string; item: string };

/** The share of a pane's width, from either side, that is its edge. */
export const EDGE_BAND = 1 / 4;

/** The stage's middle, its share of the stage each way: "Open in full". */
export const CENTER_BAND = 0.1;

/** The middle's least size each way, px, so a small stage still has one to hit. */
export const CENTER_MIN = 64;

/** The stage's middle as a drop target: the plane opens full (dnd `openDropped`). */
export type Center = { kind: "full" };

/** Where a drag over the stage lands: a spot of the drag table, or the middle. */
export type StageAim = Target | Center;

type Rect = Pick<DOMRect, "left" | "top" | "width" | "height">;

/** The drop target a pointer at (`x`, `y`) picks on a pane drawn at `rect`. */
export function edgeAt(rect: Rect, x: number, y: number): Edge {
	const fx = rect.width > 0 ? (x - rect.left) / rect.width : 0.5;
	if (fx < EDGE_BAND) return "left";
	if (fx > 1 - EDGE_BAND) return "right";
	return y - rect.top < rect.height / 2 ? "top" : "bottom";
}

/** The closest `sel` from `el`, kept only inside `within` when given. */
function inside(el: Element | null, sel: string, within?: Element): HTMLElement | null {
	const hit = el?.closest<HTMLElement>(sel) ?? null;
	return hit && (!within || within.contains(hit)) ? hit : null;
}

/**
 * Where a drop at (`x`, `y`) on `el` lands in a strip: an edge or half of the
 * pane it is in (`[data-pane]`). Null off every pane: a new column at the end
 * is the last pane's right edge. `within` bounds the lookup, so nothing
 * outside the stage is read.
 */
export function dropAt(el: Element | null, x: number, y: number, within?: Element): Drop | null {
	const pane = inside(el, "[data-pane]", within);
	if (pane?.dataset.pane) {
		return {
			plane: planeOfSlot(pane.dataset.pane),
			edge: edgeAt(pane.getBoundingClientRect(), x, y),
		};
	}
	return null;
}

/** Whether (`x`, `y`) is in the middle of a stage drawn at `rect` (`CENTER_BAND`). */
export function inCenter(rect: Rect, x: number, y: number): boolean {
	if (rect.width <= 0 || rect.height <= 0) return false;
	const w = Math.min(rect.width, Math.max(rect.width * CENTER_BAND, CENTER_MIN));
	const h = Math.min(rect.height, Math.max(rect.height * CENTER_BAND, CENTER_MIN));
	return (
		Math.abs(x - (rect.left + rect.width / 2)) <= w / 2 &&
		Math.abs(y - (rect.top + rect.height / 2)) <= h / 2
	);
}

/**
 * Where a drop at (`x`, `y`) on `el` lands on `view`, or null where it offers
 * none. `within` is the stage: its middle opens full, anywhere but an empty
 * desk.
 */
export function targetAt(
	view: StageView,
	el: Element | null,
	x: number,
	y: number,
	within?: Element,
): StageAim | null {
	if (view.kind === "desk") return { kind: "end", desk: view.desk };
	if (within && inCenter(within.getBoundingClientRect(), x, y)) return { kind: "full" };
	if (view.kind === "solo" || view.kind === "plane") {
		const pane = inside(el, "[data-pane]", within);
		if (!pane) return null;
		const edge = edgeAt(pane.getBoundingClientRect(), x, y);
		// A solo plane has no desk yet: the target only says the edge.
		if (view.kind === "solo") return { kind: "onto", desk: "", item: "", edge };
		return { kind: "onto", desk: view.desk, item: view.item, edge };
	}
	const drop = dropAt(el, x, y, within);
	return drop ? { kind: "strip", desk: view.desk, item: view.item, drop } : null;
}

/** Whether two drops in a strip name the same target. */
export function sameDrop(a: Drop | null, b: Drop | null): boolean {
	if (!a || !b) return a === b;
	if ("at" in a) return "at" in b && a.at === b.at;
	if ("column" in a) return "column" in b && a.column === b.column;
	return "plane" in b && a.plane === b.plane && a.edge === b.edge;
}

/** Whether two targets name the same place. */
export function sameTarget(a: StageAim | null, b: StageAim | null): boolean {
	if (!a || !b) return a === b;
	if (a.kind === "full" || b.kind === "full") return a.kind === b.kind;
	if (a.kind !== b.kind || a.desk !== b.desk) return false;
	if (a.kind === "end") return true;
	if (a.kind === "between") return b.kind === "between" && a.index === b.index;
	if (a.kind === "onto") return b.kind === "onto" && a.item === b.item && a.edge === b.edge;
	return b.kind === "strip" && a.item === b.item && sameDrop(a.drop, b.drop);
}

/**
 * The one drag image, for every drag source: a chip (design `dragChip`) of
 * the icon marked `data-drag-icon` and the text marked `data-drag-title`
 * under the grabbed element, not the browser's snapshot of the whole thing.
 * The icon may be carried hidden (a pane header); the chip shows it.
 * Drawn off screen, taken as the image, removed once the drag has it. A
 * source with neither mark keeps the browser's image.
 */
export function setDragChip(e: React.DragEvent, marks: ChipMarks = DRAG_MARKS): void {
	const from = e.currentTarget;
	if (!(from instanceof HTMLElement) || !e.dataTransfer.setDragImage) return;
	setChipImage(
		e.dataTransfer,
		from.querySelector(marks.icon),
		from.querySelector(marks.title)?.textContent ?? "",
	);
}

/**
 * The chip of `icon` and `text` as the drag's image: drawn off screen, taken,
 * removed once the drag has it. Neither: the browser's image stays.
 */
export function setChipImage(data: DataTransfer, icon: Element | null, text: string): void {
	if ((!icon && !text) || !data.setDragImage) return;
	const chip = dragChipOf(icon, text);
	document.body.append(chip);
	data.setDragImage(chip, CHIP_GRAB, CHIP_GRAB);
	setTimeout(() => chip.remove());
}

/** Where a drag source marks its icon and its title, as selectors under it. */
export type ChipMarks = { icon: string; title: string };

/** The marks nuspace's own sources carry. */
const DRAG_MARKS: ChipMarks = { icon: "[data-drag-icon]", title: "[data-drag-title]" };

/** Where the pointer holds the chip, px from its top left, both ways. */
export const CHIP_GRAB = 14;

/**
 * The chip itself (design `dragChip`): a copy of `icon` when given, shown
 * even when it was carried hidden, then `text`. Not yet in the document.
 * A native drag takes it as its image (`setDragChip`); a pointer drag
 * carries it under the pointer itself (../plane/arrangement/layout/drag.ts).
 */
export function dragChipOf(icon: Element | null, text: string): HTMLElement {
	const chip = document.createElement("div");
	chip.className = dragChip;
	chip.dataset.dragChip = "";
	if (icon) {
		const shown = icon.cloneNode(true) as Element;
		shown.removeAttribute("hidden");
		chip.append(shown);
	}
	const title = document.createElement("span");
	title.className = "truncate";
	title.textContent = text;
	chip.append(title);
	return chip;
}

/** A pane header's drag handlers for the pane showing `plane` at `at`: it drags as its row would. */
export function headerDragProps(at: SlotAt, plane: string) {
	return {
		draggable: true,
		onDragStart: (e: React.DragEvent) => {
			setDragChip(e);
			if (at.kind === "strip") writePane(e.dataTransfer, at.desk, at.item, plane);
			else if (at.kind === "plane") writeItem(e.dataTransfer, at.desk, at.item);
			else writePlane(e.dataTransfer, { plane, params: paramsOf(plane) });
		},
		onDragEnd: endDrag,
	};
}
