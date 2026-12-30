// The rows of a Page in order, on the Viewer's scroller. What is in view stays
// put as Blocks land, leave or grow above it, or its end does, when the Page
// follows that (./viewport/anchor.ts). The air
// between two rows is above the lower one, inside its item, and there is none
// while all of the item is hidden.
//
// Of a `lazy` List only a part of the Blocks is there. As the view comes near an
// end of it the Page is asked for more, once until the Block at that end is
// another one (the kit's edge loader).
//
// With `virtualize` they are drawn through the kit's WindowedList: only those
// near the view are mounted, and the rest stood in for by their heights
// (./viewport/virtualize.ts).

import { cn, itemKeyProps, useEdgeLoader, WindowedList } from "@nustackdev/ui-kit";
import { type ReactNode, useMemo } from "react";
import { ARRANGEMENT, emitPage } from "../core/wire";
import { type DrawnRow, rowKey } from "./layout/model";
import { useAnchor } from "./viewport/anchor";
import type { Viewport } from "./viewport/useViewport";
import { BLOCK_ESTIMATE, BLOCK_OVERSCAN } from "./viewport/virtualize";

export function List({
	rows,
	path,
	viewport,
	content,
	virtualize,
	lazy,
	follow,
	handle,
	children,
}: Viewport & {
	rows: readonly DrawnRow[];
	/** Draws a row, and the input lines in it. */
	children: (row: DrawnRow) => ReactNode;
}) {
	const { scroller, ready, correct } = useAnchor(viewport, content, follow);
	useEdgeLoader(scroller, {
		onNearEdge: (edge) => emitPage(path, ARRANGEMENT.nearEdge, { edge }),
		startKey: rows.length ? rowKey(rows[0].row) : null,
		endKey: rows.length ? rowKey(rows[rows.length - 1].row) : null,
		enabled: lazy,
	});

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
			) : ready && rows.length ? (
				<WindowedList
					keys={keys}
					scroller={scroller}
					estimate={BLOCK_ESTIMATE}
					overscan={BLOCK_OVERSCAN}
					handle={handle}
					onLayout={correct}
				>
					{(_, i) => item(rows[i], i, false)}
				</WindowedList>
			) : null}
		</div>
	);
}
