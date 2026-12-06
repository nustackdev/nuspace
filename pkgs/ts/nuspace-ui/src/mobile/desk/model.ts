// The desk screen's pure parts: the panes a desk item shows and the
// counter. Which pane a scroll stands on is the kit Pager's.
//
// A desk item shows its panes in reading order: column by column, top
// to bottom, the order the router's routes and the sidebar's strip row use.
// A plane item is one pane.

import type { Item, Link } from "../../desk/model";
import { shownLinks } from "../../desk/model";

/** The panes item `item` shows, in reading order. */
export function panesOf(item: Item): Link[] {
	return shownLinks(item);
}

/** The pane showing plane `plane`, 0 when no pane does. */
export function paneIndexOf(pages: readonly Link[], plane: string): number {
	const at = pages.findIndex((p) => p.plane === plane);
	return Math.max(0, at);
}

/** Where the pager stands, "2/3"; null for a single pane, which has no pager. */
export function paneCount(index: number, count: number): string | null {
	return count > 1 ? `${index + 1}/${count}` : null;
}
