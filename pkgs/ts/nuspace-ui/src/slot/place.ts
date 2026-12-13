// What a slot's plane menu does from where the slot sits: its place's own
// rows (../menu/PlaneMenuItems.tsx `PLACE_ROWS`). The destination rows
// (Open, Open in full, ...) are every place's alike, and go by where the
// plane is on screen (../core/open.ts), not by the menu it is asked from.
//
// Close takes the slot out of its strip, the plane item out of its desk, or
// the plane out of the tray. A solo plane has nothing to close. The links
// carry the params the slot shows: the route's on the stage, the tray's own
// in a tray.

import { closeItem, closePane, type Params, paramsOf } from "../core/router";
import type { SlotAt } from "../desk/drag";
import type { Place } from "../menu/PlaneMenuItems";
import { closeTrayPane, getTrays } from "../tray/store";
import type { SlotId } from "./id";

/** The menu's place for a slot at `at`. */
export function placeOf(at: SlotAt): Place {
	return at.kind === "plane" ? "item" : at.kind;
}

/** What closes the slot `slot` showing `planeId` at `at`: undefined on a solo plane. */
export function closeOf(
	at: SlotAt,
	planeId: string,
	slot: SlotId = planeId,
): (() => void) | undefined {
	if (at.kind === "strip") return () => closePane(at.desk, at.item, planeId);
	if (at.kind === "plane") return () => closeItem(at.desk, at.item);
	if (at.kind === "tray") return () => closeTrayPane(slot);
	return undefined;
}

/** The params the slot at `at` shows, as its links carry them. */
export function slotParams(at: SlotAt, planeId: string, slot: SlotId = planeId): Params {
	return at.kind === "tray" ? (getTrays().params[slot] ?? {}) : paramsOf(planeId);
}
