// Where a drag over the stage would land, read off the pointer against what
// the stage shows and what is under the pointer:
//
//   the middle of the stage        by itself, over all of it
//   a pane's left, right quarter   a new column on that side
//   the rest of a pane             above or below, by its half
//   an empty desk                  on it, anywhere
//
// It is the same on every pane: in a strip it is a pane there, on a Cell alone
// the two become a strip, and beside one that shows by itself they make a new
// desk. Whether a target takes the drag is the table's (../desk/dnd.ts).

import type { Route } from "../core/router";
import type { Target } from "../desk/dnd";
import type { Edge } from "../desk/model";
import { cellAround, viewerOf } from "../viewer/reveal";

/** What the stage shows, when a drop can land there. */
export type Shown = Extract<Route, { kind: "solo" | "desk" | "item" }>;

/** Where a drag lands: by itself, beside the Cell that shows by itself, or on the desk. */
export type StageAim = { kind: "full" } | { kind: "beside"; edge: Edge } | Target;

/** The part of a pane's width, from either side, that is its edge. */
const EDGE_BAND = 1 / 4;

/** The middle of the stage, the part of it each way, and its least size in px. */
const CENTER_BAND = 0.1;
const CENTER_MIN = 64;

export type Box = Pick<DOMRect, "left" | "top" | "width" | "height">;

/** The side of a pane drawn at `box` that a pointer at (`x`, `y`) picks. */
export function edgeAt(box: Box, x: number, y: number): Edge {
	const part = box.width > 0 ? (x - box.left) / box.width : 0.5;
	if (part < EDGE_BAND) return "left";
	if (part > 1 - EDGE_BAND) return "right";
	return y - box.top < box.height / 2 ? "top" : "bottom";
}

/** Whether (`x`, `y`) is in the middle of a stage drawn at `box`. */
export function inCenter(box: Box, x: number, y: number): boolean {
	const near = (at: number, start: number, size: number) =>
		size > 0 && Math.abs(at - (start + size / 2)) <= Math.max(size * CENTER_BAND, CENTER_MIN) / 2;
	return near(x, box.left, box.width) && near(y, box.top, box.height);
}

/** Where a drop at (`x`, `y`) on `el` lands, `stage` being all of it. Null off every pane. */
export function aimAt(
	shown: Shown,
	el: Element,
	x: number,
	y: number,
	stage: HTMLElement,
): StageAim | null {
	if (shown.kind === "desk") return { kind: "end", desk: shown.desk };
	if (inCenter(stage.getBoundingClientRect(), x, y)) return { kind: "full" };
	const cell = cellAround(el);
	const pane = viewerOf(cell, stage);
	if (!pane) return null;
	const edge = edgeAt(pane.getBoundingClientRect(), x, y);
	if (shown.kind === "solo") return { kind: "beside", edge };
	const { desk, item } = shown;
	return item.kind === "strip"
		? { kind: "strip", desk, item: item.id, drop: { cell, edge } }
		: { kind: "onto", desk, item: item.id, edge };
}

/**
 * What a drop there takes of the stage, in its own px: a new column the half
 * of its column, one above or below the half of its pane, and all of it for
 * the rest. `refused` covers the pane it points at. Never past what shows.
 */
export function regionOf(aim: StageAim, el: Element, stage: HTMLElement, refused: boolean): Box {
	const all = stage.getBoundingClientRect();
	const pane = viewerOf(cellAround(el), stage);
	const edge =
		aim.kind === "strip" && "edge" in aim.drop ? aim.drop.edge : "edge" in aim && aim.edge;
	let box: Box = all;
	if (pane && edge) {
		const side = edge === "left" || edge === "right";
		const column = side && !refused ? pane.closest("[data-column]") : null;
		const { left, top, width, height } = (column ?? pane).getBoundingClientRect();
		box = { left, top, width, height };
		if (!refused && side)
			box = { ...box, width: width / 2, left: edge === "right" ? left + width / 2 : left };
		else if (!refused)
			box = { ...box, height: height / 2, top: edge === "bottom" ? top + height / 2 : top };
	}
	const left = Math.max(box.left, all.left);
	const top = Math.max(box.top, all.top);
	return {
		left: left - all.left,
		top: top - all.top,
		width: Math.min(box.left + box.width, all.left + all.width) - left,
		height: Math.min(box.top + box.height, all.top + all.height) - top,
	};
}
