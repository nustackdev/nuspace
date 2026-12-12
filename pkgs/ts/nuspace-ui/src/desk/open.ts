// Opening a plane to the side, desktop's alone: a plane menu's "Open to the
// side". It has no gesture, only its menu item, as a new desk has. A plane
// on the stage already is focused there (../core/open.ts); one in the tray
// leaves it.
//
// To the side puts the plane next to the focused pane. On a solo plane it
// makes a new desk of the two, side by side. On a desk item it is a new
// column right of the focused pane. On an empty desk it is the desk's first
// item. The new pane takes focus (`placeToTheSide`).
//
// Each is the drag table's move (./dnd.ts), as if the plane were dropped
// there, so a click and a drop land the same way.

import { focusAt, linkAt, openInTray, whereIs } from "../core/open";
import { currentRoute, type Link, openDesk, openPane, openPlane } from "../core/router";
import type { DesktopMoves } from "../menu/openRows";
import { closeTrayPane } from "../tray/store";
import { canDrop, dropOn, dropOnSolo, type Payload, type Target } from "./dnd";

/** Place `link` to the side of the focused pane (see the top). */
export function placeToTheSide(link: Link): void {
	if (!link.plane) return;
	const route = currentRoute();
	const payload: Payload = { kind: "plane", link };
	if (route.kind === "solo") {
		dropOnSolo(payload, { plane: route.plane, params: route.params }, "right");
		return;
	}
	if (route.kind === "desk") {
		dropOn(payload, { kind: "end", desk: route.desk });
		openDesk(route.desk);
		return;
	}
	if (route.kind !== "item") {
		openPlane(link);
		return;
	}
	const { desk, item } = route;
	const target: Target =
		item.kind === "plane"
			? { kind: "onto", desk, item: item.id, edge: "right" }
			: { kind: "strip", desk, item: item.id, drop: { plane: route.focus, edge: "right" } };
	if (!canDrop(payload, target)) return;
	dropOn(payload, target);
	openPane(desk, item.id, link.plane);
}

/**
 * "Open to the side" of plane `plane`, with the params it shows where it is:
 * beside the focused pane of the current desk. On the stage already, a
 * focus; from the tray, its window closes first.
 */
export function openToTheSide(plane: string): void {
	const where = whereIs(plane);
	if (where.kind === "full" || where.kind === "desk") {
		focusAt(plane, where);
		return;
	}
	if (where.kind === "tray") closeTrayPane(plane);
	placeToTheSide(linkAt(plane, where));
}

/**
 * The plane menu's desktop rows (../menu/openRows.ts `DesktopRow`): Open to
 * the side, here, and Open in tray. Every desktop menu hands these; the
 * phone's hands none, so it has neither row.
 */
export const DESKTOP_MOVES: DesktopMoves = { side: openToTheSide, tray: openInTray };
