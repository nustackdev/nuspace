// Where Blocks go when somebody moves or adds one, as the events a Page hears.
//
// Everything a person does to the rows is worked out as all the new ones
// (./layout/model.ts), whatever the arrangement. A Layout gets them whole. Of a
// List only the spot goes out: right after the Block above, or before the one
// below at the top, which is the top of what is loaded and not of the Page.

import type { Path } from "@nustackdev/ui-core";
import { ARRANGEMENT, type At, emitPage, type Row } from "../core/wire";
import { readingOrder } from "./layout/model";
import type { Arrangement } from "./ref";

/** Where a new Block goes among `order`: after that one, at the top when null. */
export function under(order: readonly string[], after: string | null): At {
	if (after !== null) return { after };
	return order.length ? { before: order[0] } : {};
}

/** Where `blocks` are in `rows`, where they are one after the other, by what is next to them. */
export function spotOf(rows: readonly Row[], blocks: readonly string[]): At {
	const order = readingOrder(rows);
	const at = order.indexOf(blocks[0]);
	const rest = order.filter((id) => !blocks.includes(id));
	return under(rest, at > 0 ? order[at - 1] : null);
}

/**
 * `was` as it is after others came, went and moved to `now`: in the order of
 * `now`, with what is gone from it still behind what it came after. So it
 * remembers where each was, for as long as the window does.
 */
export function remembered(was: readonly string[], now: readonly string[]): string[] {
	const all = [...now];
	was.forEach((id, nr) => {
		if (!all.includes(id)) all.splice(nr ? all.indexOf(was[nr - 1]) + 1 : 0, 0, id);
	});
	return all;
}

/** Where `blocks` go back to among `now`: behind the nearest one that came before them in `was`, and is there still. */
export function spotBack(
	was: readonly string[],
	blocks: readonly string[],
	now: readonly string[],
): At {
	const above = was.slice(0, was.indexOf(blocks[0])).filter((id) => now.includes(id));
	return under(now, above.at(-1) ?? null);
}

/**
 * `blocks`, of the Page at `page` or of another one, go to where they are in
 * `rows`, its rows then. None of them when it is columns that are wider.
 */
export function place(page: Path, kind: Arrangement, rows: Row[], moved: readonly string[]): void {
	const blocks = readingOrder(rows).filter((id) => moved.includes(id));
	const at = kind === "layout" ? { rows } : spotOf(rows, blocks);
	emitPage(page, ARRANGEMENT.place, { blocks, at });
}
