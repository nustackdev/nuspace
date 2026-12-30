// Viewport's virtualize: with `viewport.virtualize.enabled` the List
// mounts only the rows near the view (the kit's WindowedList, drawn by
// ../List.tsx). What that asks of the Page lives here:
//
//   the sizes      a row never mounted stands in at `BLOCK_ESTIMATE` px, and
//                  `BLOCK_OVERSCAN` viewports past each side stay mounted
//   the way there  a Block not mounted is reached through its row, by the
//                  heights the list has (`toBlock`), for the commands of the
//                  program (./scroll.ts) and for what waits for a Block

import type { WindowedListHandle } from "@nustackdev/ui-kit";
import type { ScrollCommand } from "../../core/wire";
import { type DrawnRow, rowBlocks } from "../layout/model";
import { applyScroll, blockIn } from "./scroll";

/** The height in px of a row never mounted. */
export const BLOCK_ESTIMATE = 100;

/** How much past the viewport stays mounted, in viewports, on each side. */
export const BLOCK_OVERSCAN = 1;

/** How many frames the list has to be still to be there, and for how many it may travel. */
const STILL = 4;
const TRAVEL = 120;

/** Once `vp` has Block `id` in it and scrolls no more, or never. */
function whenThere(vp: HTMLElement, id: string, then: () => void): void {
	let [top, still] = [Number.NaN, 0];
	const look = (left: number) => {
		still = blockIn(vp, id) && vp.scrollTop === top ? still + 1 : 0;
		top = vp.scrollTop;
		if (still === STILL) then();
		else if (left > 0) requestAnimationFrame(() => look(left - 1));
	};
	look(TRAVEL);
}

/**
 * Bring Block `id` into a windowed List's viewport: its row through the list,
 * and in a strip, which may be taller than the view, then the Block itself by
 * `within`. False when the list isn't there yet, or holds no such Block.
 */
export function toBlock(
	list: WindowedListHandle | null,
	rows: readonly DrawnRow[],
	vp: HTMLElement,
	id: string,
	to: Parameters<WindowedListHandle["scrollToKey"]>[1],
	within: () => void,
): boolean {
	const row = rows.find((r) => rowBlocks(r.row).includes(id));
	if (!row || !list?.scrollToKey(row.key, to)) return false;
	if (row.row.kind === "strip") whenThere(vp, id, within);
	return true;
}

/**
 * Apply one command to a windowed List's viewport: a Block through its row,
 * the bottom as the last row at the viewport's end, the top as it is. False
 * while the list is not there yet or holds no such Block.
 */
export function applyWindowed(
	list: WindowedListHandle | null,
	rows: readonly DrawnRow[],
	vp: HTMLElement,
	cmd: ScrollCommand,
): boolean {
	const { smooth } = cmd;
	if (cmd.to === "block")
		return toBlock(list, rows, vp, cmd.block, { align: "start", smooth }, () => {
			applyScroll(vp, cmd);
		});
	const last = rows.at(-1);
	if (cmd.to === "top" || !list || !last) return applyScroll(vp, cmd);
	return list.scrollToKey(last.key, { align: "end", smooth });
}
