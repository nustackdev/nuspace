// Viewport's follow: `viewport.follow {mode: "bottom"}` keeps the body at its
// end as it grows. The person scrolling up pauses it, coming back to the end
// resumes it. The scroll anchor of the Blocks (../List.tsx) is not in the way:
// it moves the view only as much as what is in it moved.
//
// Growth is heard with a ResizeObserver on the Page's content and on the
// viewport itself (a Viewer made shorter is growth too). A scroll that moves
// the body down never pauses: only a move up does, so a smooth scroll to the
// end, or the browser clamping the top when content shrinks, keeps following.

import { type RefObject, useEffect, useRef } from "react";
import type { Follow } from "../../core/wire";

/** Within this many px of the end reads as at the end: subpixel rounding, zoom. */
const AT_END_SLACK = 2;

/** Whether the viewport shows its end. */
export function atEnd(vp: HTMLElement): boolean {
	return vp.scrollHeight - vp.scrollTop - vp.clientHeight <= AT_END_SLACK;
}

/** Keep `viewport` at its end as `content` grows, while `follow` is bottom. */
export function useFollow(
	viewport: RefObject<HTMLElement | null>,
	content: RefObject<HTMLElement | null>,
	follow: Follow,
): void {
	const pinned = useRef(true);
	useEffect(() => {
		const vp = viewport.current;
		const body = content.current;
		if (follow !== "bottom" || !vp || !body) return;
		pinned.current = true;
		vp.scrollTop = vp.scrollHeight;
		let last = vp.scrollTop;
		const onScroll = () => {
			const top = vp.scrollTop;
			if (atEnd(vp)) pinned.current = true;
			else if (top < last) pinned.current = false;
			last = top;
		};
		const grew = new ResizeObserver(() => {
			if (pinned.current) vp.scrollTop = vp.scrollHeight;
			last = vp.scrollTop;
		});
		grew.observe(body);
		grew.observe(vp);
		vp.addEventListener("scroll", onScroll, { passive: true });
		return () => {
			grew.disconnect();
			vp.removeEventListener("scroll", onScroll);
		};
	}, [follow, viewport, content]);
}
