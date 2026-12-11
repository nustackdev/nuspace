// Opening a plane to the side, desktop's alone: a plane menu's "Open to the
// side" and an Option Cmd click on a link (`linkRule`, the shell's and the
// sidebar's anchor rule on top of ../core/open.ts `openRule`). A plane on the
// stage already is focused there (../core/open.ts); one in the tray leaves it.
//
// Option alone is a plain click: browsers take it for their own (Zen's
// Glance, a download in Chrome and Safari). Zen's Glance also takes any odd
// count of modifiers with Option, so a gesture added here has to hold an
// even count. A new desk has no gesture, only its menu item.
//
// To the side puts the plane next to where the click came from. On a solo
// plane it makes a new desk of the two, side by side. On a desk item it is a
// new column right of the pane the link sits in, or of the focused pane when
// the link is outside any pane (a sidebar row, a tray pane). On an empty desk
// it is the desk's first item. The new pane takes focus (`placeToTheSide`).
//
// Both are the drag table's moves (./dnd.ts), as if the plane were dropped
// there, so a click and a drop land the same way.

import type { AnchorRule } from "@nustackdev/ui-kit";
import { focusAt, focusLink, linkAt, openRule, trayPaneOf, whereIs } from "../core/open";
import {
	currentRoute,
	type Link,
	openDesk,
	openPane,
	openPlane,
	paneOf,
	planeLinkOf,
} from "../core/router";
import { closeTrayPane } from "../tray/store";
import { canDrop, dropOn, dropOnSolo, type Payload, type Target } from "./dnd";
import * as M from "./model";

/** Place `link` to the side of the pane showing `pane`, or of the focused one when "" (see the top). */
export function placeToTheSide(link: Link, pane = ""): void {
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
	const from = item.kind === "strip" && pane && M.locate(item, pane) ? pane : route.focus;
	const target: Target =
		item.kind === "plane"
			? { kind: "onto", desk, item: item.id, edge: "right" }
			: { kind: "strip", desk, item: item.id, drop: { plane: from, edge: "right" } };
	if (!canDrop(payload, target)) return;
	dropOn(payload, target);
	openPane(desk, item.id, link.plane);
}

/**
 * "Open to the side" of a plane (`to` its id: with the params it shows where
 * it is), and Option Cmd on a link (`to` the link, `pane` the stage pane it
 * sits in): beside the focused pane of the current desk. On the stage
 * already, a focus; from the tray, its window closes first.
 */
export function openToTheSide(to: string | Link, pane = ""): void {
	const plane = typeof to === "string" ? to : to.plane;
	const where = whereIs(plane);
	if (where.kind === "full" || where.kind === "desk") {
		focusAt(plane, where);
		return;
	}
	if (where.kind === "tray") closeTrayPane(plane);
	// A bare link (a sidebar row's) takes the params the plane shows.
	const bare = typeof to === "string" || Object.keys(to.params).length === 0;
	placeToTheSide(bare ? linkAt(plane, where) : to, pane);
}

/**
 * The shell's and the sidebar's anchor rule: Option Cmd to the side, the
 * rest ../core/open.ts `openRule`. Option Cmd on a link in content (a stage
 * or tray pane) focuses a plane on screen already, as every content link
 * does (`focusLink`); on a sidebar row it is "Open to the side".
 */
export const linkRule: AnchorRule = (href, gesture, anchor, event) => {
	const link = gesture === "alt-mod" ? planeLinkOf(href) : null;
	if (!link) return openRule(href, gesture, anchor, event);
	const pane = paneOf(anchor);
	if (!focusLink(link, pane || trayPaneOf(anchor))) openToTheSide(link, pane);
	return true;
};
