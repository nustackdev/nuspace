// The rows of a Page in order, on the Viewer's scroller. What is in view stays
// put as Blocks land, leave or grow above it (the kit's scroll anchor). The air
// between two rows is above the lower one, inside its item, and there is none
// while all of the item is hidden.
//
// With `virtualize` they are drawn through the kit's WindowedList: only those
// near the view are mounted, and the rest stood in for by their heights
// (./viewport/virtualize.ts).

import { cn, itemKeyProps, useScrollAnchor, WindowedList } from "@nustackdev/ui-kit";
import { type ReactNode, useEffect, useMemo, useState } from "react";
import type { DrawnRow } from "./layout/model";
import type { Viewport } from "./viewport/useViewport";
import { BLOCK_ESTIMATE, BLOCK_OVERSCAN } from "./viewport/virtualize";

export function List({
	rows,
	viewport,
	content,
	virtualize,
	handle,
	children,
}: Viewport & {
	rows: readonly DrawnRow[];
	/** Draws a row, and the input lines in it. */
	children: (row: DrawnRow) => ReactNode;
}) {
	// Read once they are there: they are set after the first commit.
	const [box, setBox] = useState<{ scroller: HTMLElement | null; content: HTMLElement | null }>();
	useEffect(
		() => setBox({ scroller: viewport.current, content: content.current }),
		[viewport, content],
	);
	const anchor = useScrollAnchor(box?.scroller ?? null, { content: box?.content ?? null });

	const keys = useMemo(() => rows.map((r) => r.key), [rows]);

	const item = (row: DrawnRow, i: number, marked: boolean) => (
		<div
			key={row.key}
			// Windowed, the list's own box around it has the mark.
			{...(marked ? itemKeyProps(row.key) : null)}
			className={cn(
				"flex flex-col gap-doc-block-gap",
				i > 0 && "has-[>:not([hidden])]:pt-doc-block-gap",
			)}
		>
			{children(row)}
		</div>
	);

	return (
		// Hidden while it shows nothing, or the gap under it would push the input line down.
		<div ref={content} className="not-has-[>*>:not([hidden])]:hidden">
			{!virtualize ? (
				rows.map((row, i) => item(row, i, true))
			) : box && rows.length ? (
				<WindowedList
					keys={keys}
					scroller={box.scroller}
					estimate={BLOCK_ESTIMATE}
					overscan={BLOCK_OVERSCAN}
					handle={handle}
					onLayout={anchor.correct}
				>
					{(_, i) => item(rows[i], i, false)}
				</WindowedList>
			) : null}
		</div>
	);
}
