// What is in view stays put while the Page changes: the kit's scroll anchor on
// the Viewer's scroller, over the Blocks. With `viewport.follow {mode: "bottom"}`
// it is the end that stays in view as the Page grows. The person scrolling up
// pauses that, and back at the end it goes on. The browser moving the view, as
// content above it shrinks, doesn't.

import { type ScrollAnchor, useScrollAnchor } from "@nustackdev/ui-kit";
import { type RefObject, useEffect, useState } from "react";
import type { Follow } from "../../core/wire";

/** The scroller, once it is there, and what puts the view right after a change of one's own. */
export type Anchor = { scroller: HTMLElement | null; ready: boolean } & Pick<
	ScrollAnchor,
	"correct"
>;

export function useAnchor(
	viewport: RefObject<HTMLElement | null>,
	content: RefObject<HTMLElement | null>,
	follow: Follow,
): Anchor {
	// Read once they are there: they are set after the first commit.
	const [box, setBox] = useState<{ scroller: HTMLElement | null; content: HTMLElement | null }>();
	useEffect(
		() => setBox({ scroller: viewport.current, content: content.current }),
		[viewport, content],
	);
	const scroller = box?.scroller ?? null;
	const bottom = follow === "bottom";
	const { correct, pin } = useScrollAnchor(scroller, { content: box?.content ?? null, bottom });
	// Told to follow: to the end now, and held there from then on.
	useEffect(() => {
		if (scroller && bottom) pin();
	}, [scroller, bottom, pin]);
	return { scroller, ready: box !== undefined, correct };
}
