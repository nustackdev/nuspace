// The Page on the Viewer's scroller, by its kind: what it reports of the scroll
// and the size, the commands of its program, whether it follows its end, and
// whether only the Blocks near the view are mounted.

import type { Path } from "@nustackdev/ui-core";
import type { WindowedListHandle } from "@nustackdev/ui-kit";
import { type RefObject, useLayoutEffect, useMemo, useRef } from "react";
import type { DrawnRow } from "../layout/model";
import { type Kind, usePageFollow } from "../ref";
import { useFollow } from "./follow";
import { useScreen } from "./screen";
import { type ApplyScroll, useScroll } from "./scroll";
import { applyWindowed } from "./virtualize";

/** What the Blocks are drawn on (../List.tsx). */
export type Viewport = {
	/** The Viewer's scroller, there once the Page is mounted. */
	viewport: RefObject<HTMLElement | null>;
	/** For the element around the Blocks: its growth is the Page's. */
	content: RefObject<HTMLDivElement | null>;
	/** Mount only the Blocks near the view. */
	virtualize: boolean;
	/** Filled with the windowed list's handle; empty while drawn plainly. */
	handle: RefObject<WindowedListHandle | null>;
};

export function useViewport(
	path: Path,
	rows: readonly DrawnRow[],
	{ scroll, screen, virtualize }: Kind["viewport"],
): Viewport {
	const viewport = useRef<HTMLElement | null>(null);
	const content = useRef<HTMLDivElement | null>(null);
	const handle = useRef<WindowedListHandle | null>(null);
	// The Viewer scrolls, and the Viewer is not the Page's (../../viewer/Viewer.tsx).
	useLayoutEffect(() => {
		const scroller = "[data-radix-scroll-area-viewport]";
		viewport.current = content.current?.closest<HTMLElement>(scroller) ?? null;
	}, []);

	// A windowed List takes its commands through its list, which reaches a
	// Block not mounted; the rows are read when one applies.
	const now = useRef(rows);
	now.current = rows;
	const apply = useMemo<ApplyScroll | undefined>(
		() =>
			virtualize ? (vp, cmd) => applyWindowed(handle.current, now.current, vp, cmd) : undefined,
		[virtualize],
	);
	useScroll(path, viewport, content, { scroll, apply });
	useScreen(path, viewport, screen);
	useFollow(viewport, content, usePageFollow(path));
	return { viewport, content, virtualize, handle };
}
