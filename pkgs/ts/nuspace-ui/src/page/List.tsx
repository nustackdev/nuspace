// The Blocks of a Page, one per row in order, on the pane's scroller. What is
// in view stays put as Blocks land, leave or grow above it (the kit's scroll
// anchor). The air between two Blocks is above the lower one, inside its item,
// and there is none while all of the item is hidden.
//
// With `virtualize` they are drawn through the kit's WindowedList: only those
// near the view are mounted, and the rest stood in for by their heights
// (./viewport/virtualize.ts).

import { cn, itemKeyProps, useScrollAnchor, WindowedList } from "@nustackdev/ui-kit";
import { type ReactNode, useEffect, useState } from "react";
import type { Viewport } from "./viewport/useViewport";
import { BLOCK_ESTIMATE, BLOCK_OVERSCAN } from "./viewport/virtualize";

export function List({
	ids,
	viewport,
	content,
	virtualize,
	handle,
	children,
}: Viewport & {
	ids: readonly string[];
	/** Draws Block `id`, and the input line under it. */
	children: (id: string) => ReactNode;
}) {
	// Read once they are there: they are set after the first commit.
	const [box, setBox] = useState<{ scroller: HTMLElement | null; content: HTMLElement | null }>();
	useEffect(
		() => setBox({ scroller: viewport.current, content: content.current }),
		[viewport, content],
	);
	const anchor = useScrollAnchor(box?.scroller ?? null, { content: box?.content ?? null });

	const item = (id: string, i: number, marked: boolean) => (
		<div
			key={id}
			// Windowed, the list's own box around it has the mark.
			{...(marked ? itemKeyProps(id) : null)}
			className={cn(
				"flex flex-col gap-doc-block-gap",
				i > 0 && "has-[>:not([hidden])]:pt-doc-block-gap",
			)}
		>
			{children(id)}
		</div>
	);

	return (
		// Hidden while it shows nothing, or the gap under it would push the input line down.
		<div ref={content} className="not-has-[>*>:not([hidden])]:hidden">
			{!virtualize ? (
				ids.map((id, i) => item(id, i, true))
			) : box && ids.length ? (
				<WindowedList
					keys={ids}
					scroller={box.scroller}
					estimate={BLOCK_ESTIMATE}
					overscan={BLOCK_OVERSCAN}
					handle={handle}
					onLayout={anchor.correct}
				>
					{(id, i) => item(id, i, false)}
				</WindowedList>
			) : null}
		</div>
	);
}
