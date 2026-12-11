// What a pane's plane menu can do from where the pane sits: its place's own
// rows (../menu/PlaneMenuItems.tsx `PLACE_ROWS`), as actions.
//
//   strip, item  Move to tray, Close
//   solo         Open to the side, Move to tray (not the home plane)
//   tray         Move to stage, Move to the side, Close
//
// Close takes the pane out of its strip, the plane item out of its desk, or
// the pane out of the tray. A solo plane has nothing to close. The links
// carry the params the pane shows: the route's on the stage, the tray's own
// in a tray.

import { closeItem, closePane, type Params, paramsOf } from "../core/router";
import type { PaneAt } from "../desk/drag";
import { openToTheSide } from "../desk/open";
import type { Place } from "../menu/PlaneMenuItems";
import { paneTrayer, trayToTheSide } from "../tray/open";
import { closeTrayPane, getTrays, trayToFull } from "../tray/store";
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

/** The place's own actions of the pane `paneId` at `at` showing `planeId`. */
export function placeActions(at: PaneAt, planeId: string, paneId: PaneId = planeId) {
	const tray = at.kind === "tray";
	return {
		open: tray ? () => trayToFull(paneId) : undefined,
		side: tray
			? () => trayToTheSide(paneId)
			: at.kind === "solo"
				? () => openToTheSide({ plane: planeId, params: paramsOf(planeId) })
				: undefined,
		tray: paneTrayer(at, planeId),
		close: closeOf(at, planeId, paneId),
	};
}
