// One item of a List: the box a cell (and the input line under it) draws in.
//
// Drawn plainly, the box carries the cell's key as the kit's item marker
// (`itemKeyProps`), so the scroll anchor finds it; drawn through the kit's
// WindowedList, the list's own item box carries it and this one is unmarked.
// The air between cells is padding inside the box (`spaced`, the List's
// every item but its first), so a measured height holds it and a windowed
// List sums true.
// A cell that has drawn nothing yet holds its own minimum height (its frame,
// ../../../cellframe), not this box.

import { cn, itemKeyProps } from "@nustackdev/ui-kit";
import type * as React from "react";

/** The air between two cells, above the lower one. */
const SPACED = "pt-doc-cell-gap";

export function ListItem({
	id,
	marked,
	spaced,
	children,
}: {
	id: string;
	/** Carries the item marker: the List draws plainly. */
	marked: boolean;
	/** Holds the air between it and the item above, inside the box. */
	spaced: boolean;
	children: React.ReactNode;
}) {
	return (
		<div
			data-list-item=""
			{...(marked ? itemKeyProps(id) : null)}
			className={cn("flex flex-col gap-doc-cell-gap", spaced && SPACED)}
		>
			{children}
		</div>
	);
}
