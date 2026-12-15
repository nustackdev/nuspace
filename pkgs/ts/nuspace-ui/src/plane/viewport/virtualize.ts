// Viewport's virtualize: with `viewport.virtualize.enabled` a List mounts
// only the cells near the view (the kit's WindowedList, drawn by
// ../arrangement/list/List.tsx). What that asks of the plane lives here:
//
//   the sizes      a cell never mounted stands in at `CELL_ESTIMATE` px, and
//                  `CELL_OVERSCAN` viewports past each side stay mounted
//   the commands   `viewport.scroll_to` goes through the list's
//                  `scrollToKey`, so a cell not mounted is reached by the
//                  heights the list has (./scroll.ts)

import type { WindowedListHandle } from "@nustackdev/ui-kit";
import type { ScrollCommand } from "../base/ref";
import { applyScroll } from "./scroll";

/** The height in px of a cell never mounted. */
export const CELL_ESTIMATE = 100;

/** How much past the viewport stays mounted, in viewports, on each side. */
export const CELL_OVERSCAN = 1;

/**
 * Apply one command to a windowed List's viewport: a cell through the list,
 * the bottom as its last cell at the viewport's end, the top as it is. False
 * while the list is not there yet or holds no such cell.
 */
export function applyWindowed(
	list: WindowedListHandle | null,
	last: string | null,
	vp: HTMLElement,
	cmd: ScrollCommand,
): boolean {
	if (cmd.to === "top") return applyScroll(vp, cmd);
	const key = cmd.to === "cell" ? cmd.cell : last;
	if (!list || key === null) return cmd.to === "bottom" && applyScroll(vp, cmd);
	return list.scrollToKey(key, { align: cmd.to === "cell" ? "start" : "end", smooth: cmd.smooth });
}
