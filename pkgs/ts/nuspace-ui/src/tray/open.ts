// Opening a plane in the tray: a plane menu's "Open in tray", or a pane's
// "Move to tray". Each adds the plane to the stack and opens its tray pane;
// the tray holds a plane once, so one there already opens in place. A plane
// the stage shows leaves the stage first, so it opens unlocked (./store.ts
// `trayPlane`). No key or click gesture yet: the last one was Zen's.
//
// A pane's move takes the pane out of where it is first and then trays it:
// out of its strip (`closePane`), its plane item out of the desk
// (`closeItem`), or, on a solo plane, the stage goes home. Home's own plane has
// nowhere to leave to, so it has no move, nor has a pane already in a tray.
//
// A tray pane's own moves go the other way: "Move to stage" (the plane solo,
// ./store.ts `trayToFull`) and "Move to the side" (`trayToTheSide`), each
// closing the tray pane first.
//
// The decision (`paneTrayMove`) is pure; the rest only reads the route and
// calls the router and the tray store.

import { paramsOf, planeLinkOf } from "../core/router";
import type { PaneAt } from "../desk/drag";
import { openToTheSide } from "../desk/open";
import type { StageMove } from "./model";
import { closeTrayPane, moveOut, trayLink } from "./store";

/**
 * The move that trays the pane at `at`, or null where it has none: a pane
 * already in a tray, or the solo home plane (`home`, "" while the roles
 * are unknown, when a solo pane has none either).
 */
export function paneTrayMove(at: PaneAt, plane: string, home: string): StageMove | null {
	if (at.kind === "tray") return null;
	if (at.kind === "solo") return home && home !== plane ? { kind: "solo", home } : null;
	return { kind: at.kind, desk: at.desk, item: at.item };
}

/** The "Open in tray" action of the pane at `at`, or undefined where it has none. */
export function paneTrayer(at: PaneAt, plane: string): (() => void) | undefined {
	const move = paneTrayMove(at, plane, planeLinkOf("/")?.plane ?? "");
	if (!move) return undefined;
	return () => moveOut(move, { plane, params: paramsOf(plane) });
}

/** Move the tray `id` onto the stage to the side of the focused pane: "Move to the side". */
export function trayToTheSide(id: string): void {
	const link = trayLink(id);
	closeTrayPane(id);
	openToTheSide(link);
}
