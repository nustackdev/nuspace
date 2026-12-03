// Opening a plane in a window: a plane menu's "Open in window", or a pane's
// same item. Each adds the plane to the stack and opens its window; a plane
// main shows leaves main first, so it opens unlocked (./store.ts
// `floatPlane`). No key or click gesture yet: the last one was Zen's.
//
// A pane's move takes the pane out of where it is first and then floats it:
// out of its strip (`closePane`), its plane item out of the desk
// (`closeItem`), or, on a solo plane, main goes home. Home's own plane has
// nowhere to leave to, so it has no move, nor has a pane already in a float.
//
// The decision (`paneFloatMove`) is pure; the rest only reads the route and
// calls the router and the float store.

import { paramsOf, planeLinkOf } from "../core/router";
import type { PaneAt } from "../desk/drag";
import type { MainMove } from "./model";
import { moveOut } from "./store";

/**
 * The move that floats the pane at `at`, or null where it has none: a pane
 * already in a float, or the solo home plane (`home`, "" while the roles
 * are unknown, when a solo pane has none either).
 */
export function paneFloatMove(at: PaneAt, plane: string, home: string): MainMove | null {
	if (at.kind === "float") return null;
	if (at.kind === "solo") return home && home !== plane ? { kind: "solo", home } : null;
	return { kind: at.kind, desk: at.desk, item: at.item };
}

/** The "Open in window" action of the pane at `at`, or undefined where it has none. */
export function paneFloater(at: PaneAt, plane: string): (() => void) | undefined {
	const move = paneFloatMove(at, plane, planeLinkOf("/")?.plane ?? "");
	if (!move) return undefined;
	return () => moveOut(move, { plane, params: paramsOf(plane) });
}
