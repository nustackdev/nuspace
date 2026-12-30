// "Open to the side" in the menu of a Cell: next to the pane that has the
// focus. Beside a Cell that shows by itself it makes a new desk of the two, on a
// desk it is a new column, and on an empty one the first item. Each is the move
// of a drop there (./dnd.ts), so a click and a drop do the same.

import { goToShown, withParams } from "../core/open";
import { currentRoute, openDesk, openPane, openSolo } from "../core/router";
import type { Link } from "../core/wire";
import type { Payload } from "../drag/payload";
import { canDrop, dropOn, dropOnSolo, type Target } from "./dnd";

export function openToTheSide(link: Link): void {
	if (goToShown(link.cell)) return;
	const route = currentRoute();
	const payload: Payload = { kind: "link", link: withParams(link) };
	if (route.kind === "solo") {
		dropOnSolo(payload, { cell: route.cell, params: route.params }, "right");
	} else if (route.kind === "desk") {
		dropOn(payload, { kind: "end", desk: route.desk });
		openDesk(route.desk);
	} else if (route.kind === "item") {
		const { desk, item, focus } = route;
		const target: Target =
			item.kind === "cell"
				? { kind: "onto", desk, item: item.id, edge: "right" }
				: { kind: "strip", desk, item: item.id, drop: { cell: focus, edge: "right" } };
		if (!canDrop(payload, target)) return;
		dropOn(payload, target);
		openPane(desk, item.id, link.cell);
	} else openSolo(link);
}
