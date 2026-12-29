// Viewport's virtualize: with `viewport.virtualize.enabled` the List
// mounts only the Blocks near the view (the kit's WindowedList, drawn by
// ../List.tsx). What that asks of the Page lives here:
//
//   the sizes      a Block never mounted stands in at `BLOCK_ESTIMATE` px, and
//                  `BLOCK_OVERSCAN` viewports past each side stay mounted
//   the commands   `viewport.scroll_to` goes through the list's
//                  `scrollToKey`, so a Block not mounted is reached by the
//                  heights the list has (./scroll.ts)

import type { WindowedListHandle } from "@nustackdev/ui-kit";
import type { ScrollCommand } from "../../core/wire";
import { applyScroll } from "./scroll";

/** The height in px of a Block never mounted. */
export const BLOCK_ESTIMATE = 100;

/** How much past the viewport stays mounted, in viewports, on each side. */
export const BLOCK_OVERSCAN = 1;

/**
 * Apply one command to a windowed List's viewport: a Block through the list,
 * the bottom as its last Block at the viewport's end, the top as it is. False
 * while the list is not there yet or holds no such Block.
 */
export function applyWindowed(
	list: WindowedListHandle | null,
	last: string | null,
	vp: HTMLElement,
	cmd: ScrollCommand,
): boolean {
	if (cmd.to === "top") return applyScroll(vp, cmd);
	const key = cmd.to === "block" ? cmd.block : last;
	if (!list || key === null) return cmd.to === "bottom" && applyScroll(vp, cmd);
	return list.scrollToKey(key, { align: cmd.to === "block" ? "start" : "end", smooth: cmd.smooth });
}
