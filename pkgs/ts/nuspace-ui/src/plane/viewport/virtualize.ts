// Viewport's virtualize: with `viewport.virtualize.enabled` a List mounts
// only the cells near the view (the kit's WindowedList, drawn by
// ../arrangement/list/List.tsx). What that asks of the plane lives here:
//
//   the sizes      a cell never mounted stands in at `CELL_ESTIMATE` px, and
//                  `CELL_OVERSCAN` viewports past each side stay mounted
//   the rows       a cell scrolled out unmounts, its frame hides it and the
//                  server stops feeding it, but its last row is kept
//                  (../../space/store.ts `keepRow`) for as long as the List
//                  holds it, so scrolled back it draws at once
//   the commands   `viewport.scroll_to` goes through the list's
//                  `scrollToKey`, so a cell not mounted is reached by the
//                  heights the list has (./scroll.ts)

import type { WindowedListHandle } from "@nustackdev/ui-kit";
import { useEffect, useRef } from "react";
import { keepRow } from "../../space/store";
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

/**
 * Keep the rows of `ids` while `on` and while they are held: an id kept
 * once however often it moves, let go when it leaves or `on` turns off.
 * O(ids) per change of them.
 */
export function useKeptRows(ids: readonly string[], on: boolean): void {
	const kept = useRef(new Map<string, () => void>());
	useEffect(() => {
		const now = new Set(on ? ids : []);
		for (const [id, release] of kept.current) {
			if (now.has(id)) continue;
			release();
			kept.current.delete(id);
		}
		for (const id of now) if (!kept.current.has(id)) kept.current.set(id, keepRow(id));
	}, [ids, on]);
	useEffect(() => {
		const all = kept.current;
		return () => {
			for (const release of all.values()) release();
			all.clear();
		};
	}, []);
}
