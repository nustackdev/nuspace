// Opening a plane in the tray: a plane menu's "Open in tray", or a pane's
// same item. Each adds the plane to the stack and opens its tray pane; a plane
// the stage shows leaves the stage first, so it opens unlocked (./store.ts
// `trayPlane`). No key or click gesture yet: the last one was Zen's.
//
// A pane's move takes the pane out of where it is first and then trays it:
// out of its strip (`closePane`), its plane item out of the desk
// (`closeItem`), or, on a solo plane, the stage goes home. Home's own plane has
// nowhere to leave to, so it has no move, nor has a pane already in a tray.
//
// "Open again in tray" (`paneTrayAgain`) moves nothing: the pane stays and
// the plane opens in a tray of its own beside it, a second pane with its own
// run, with the params this pane shows.
//
// The decision (`paneTrayMove`) is pure; the rest only reads the route and
// calls the router and the tray store.

import { paramsOf, planeLinkOf } from "../core/router";
import type { PaneAt } from "../desk/drag";
import type { StageMove } from "./model";
import { moveOut, trayAgain } from "./store";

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

/** The "Open again in tray" action of the stage pane at `at` showing `plane`. A tray pane's is in its own menu. */
export function paneTrayAgain(at: PaneAt, plane: string): (() => void) | undefined {
	if (at.kind === "tray") return undefined;
	return () => trayAgain({ plane, params: paramsOf(plane) });
}
