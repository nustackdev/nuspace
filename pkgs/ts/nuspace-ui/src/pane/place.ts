// What a pane's plane menu does from where the pane sits: its place's own
// rows (../menu/PlaneMenuItems.tsx `PLACE_ROWS`). The destination rows
// (Open, Open in full, ...) are every place's alike, and go by where the
// plane is on screen (../core/open.ts), not by the menu it is asked from.
//
// Close takes the pane out of its strip, the plane item out of its desk, or
// the pane out of the tray. A solo plane has nothing to close. The links
// carry the params the pane shows: the route's on the stage, the tray's own
// in a tray.

import { closeItem, closePane, type Params, paramsOf } from "../core/router";
import type { PaneAt } from "../desk/drag";
import type { Place } from "../menu/PlaneMenuItems";
import { closeTrayPane, getTrays } from "../tray/store";
import type { PaneId } from "./id";

/** The menu's place for a pane at `at`. */
export function placeOf(at: PaneAt): Place {
	return at.kind === "plane" ? "item" : at.kind;
}

/** What closes the pane `paneId` showing `planeId` at `at`: undefined on a solo plane. */
export function closeOf(
	at: PaneAt,
	planeId: string,
	paneId: PaneId = planeId,
): (() => void) | undefined {
	if (at.kind === "strip") return () => closePane(at.desk, at.item, planeId);
	if (at.kind === "plane") return () => closeItem(at.desk, at.item);
	if (at.kind === "tray") return () => closeTrayPane(paneId);
	return undefined;
}

/** The params the pane at `at` shows, as its links carry them. */
export function paneParams(at: PaneAt, planeId: string, paneId: PaneId = planeId): Params {
	return at.kind === "tray" ? (getTrays().params[paneId] ?? {}) : paramsOf(planeId);
}
