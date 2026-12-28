// The Blocks of a Page, one per row in order, on the pane's scroller. What is
// in view stays put as Blocks land, leave or grow above it (the kit's scroll
// anchor). The air between two Blocks is above the lower one, inside its item,
// and there is none while all of the item is hidden.

import { cn, itemKeyProps, useScrollAnchor } from "@nustackdev/ui-kit";
import { type ReactNode, useEffect, useRef, useState } from "react";

export function List({
	ids,
	children,
}: {
	ids: readonly string[];
	/** Draws Block `id`, and the input line under it. */
	children: (id: string) => ReactNode;
}) {
	const ref = useRef<HTMLDivElement | null>(null);
	const [content, setContent] = useState<HTMLElement | null>(null);
	useEffect(() => setContent(ref.current), []);
	// The pane scrolls, and the pane is not the Page's (../solo/Solo.tsx).
	const scroller = content?.closest<HTMLElement>("[data-radix-scroll-area-viewport]") ?? null;
	useScrollAnchor(scroller, { content });

	return (
		// Hidden while it shows nothing, or the gap under it would push the input line down.
		<div ref={ref} className="not-has-[>*>:not([hidden])]:hidden">
			{ids.map((id, i) => (
				<div
					key={id}
					{...itemKeyProps(id)}
					className={cn(
						"flex flex-col gap-doc-block-gap",
						i > 0 && "has-[>:not([hidden])]:pt-doc-block-gap",
					)}
				>
					{children(id)}
				</div>
			))}
		</div>
	);
}
