// Scrollbar: the prog reads and drives the slot's scroll. The UI half of
// the mixin (../ref.ts); the viewport is the slot's (../../slot/host.ts).
//
//   follow     command {mode}: "bottom" keeps the body at its end as it
//              grows. The person scrolling up pauses it, coming back to the
//              end resumes it. The pause is the browser's alone
//   scroll_to  command {to: top|bottom|cell, cell?, seq}: one shot, applied
//              once per new seq; the seq applied last is kept on the node
//              too (`scrolled`), so a remount or the same command landing
//              again moves nothing
//   scroll     event {top, height, max}, throttled, sent only while the
//              prog listens; the same is kept for the prog's `scroll` read
//
// Growth is heard with a ResizeObserver on the plane's content and on the
// viewport itself (a slot made shorter is growth too). A scroll that moves
// the body down never pauses: only a move up does, so a smooth scroll to the
// end, or the browser clamping the top when content shrinks, keeps following.
//
// Commands apply whatever `caps` says: a prog that sends one means it. The
// event and the read are the cap's.

import type { Path } from "@nustackdev/ui-core";
import { type RefObject, useCallback, useEffect, useRef } from "react";
import {
	emitPlane,
	type Follow,
	keepScroll,
	markScrolled,
	type ScrollCommand,
	type ScrollState,
	usePlaneCommand,
	usePlaneFollow,
	usePlaneScrolled,
} from "../ref";

/** Within this many px of the end reads as at the end: subpixel rounding, zoom. */
const AT_END_SLACK = 2;

/** At most one `scroll` event per this many ms; the last position always goes. */
export const SCROLL_THROTTLE_MS = 100;

/** Whether the viewport shows its end. */
export function atEnd(vp: HTMLElement): boolean {
	return vp.scrollHeight - vp.scrollTop - vp.clientHeight <= AT_END_SLACK;
}

function scrollTop(vp: HTMLElement, top: number, smooth: boolean): void {
	if (smooth && typeof vp.scrollTo === "function") vp.scrollTo({ top, behavior: "smooth" });
	else vp.scrollTop = top;
}

/**
 * Apply one command to the viewport. False when it cannot yet: the cell it
 * names is not drawn. Scrolls the viewport alone, never the strip around it.
 */
export function applyScroll(vp: HTMLElement, cmd: ScrollCommand): boolean {
	if (cmd.to === "top") {
		scrollTop(vp, 0, cmd.smooth);
		return true;
	}
	if (cmd.to === "bottom") {
		scrollTop(vp, vp.scrollHeight, cmd.smooth);
		return true;
	}
	// Ids are slugs (key chars), so they sit in a selector as they are.
	const el = vp.querySelector<HTMLElement>(`[data-cell="${cmd.cell}"]`);
	if (!el) return false;
	const top = el.getBoundingClientRect().top - vp.getBoundingClientRect().top + vp.scrollTop;
	scrollTop(vp, top, cmd.smooth);
	return true;
}

/** Where the viewport is scrolled to, as the event and the read say it. */
export function scrollOf(vp: HTMLElement): ScrollState {
	return {
		top: vp.scrollTop,
		height: vp.clientHeight,
		max: Math.max(0, vp.scrollHeight - vp.clientHeight),
	};
}

/**
 * Drive the viewport: follow while asked, and each new one shot command
 * once. A command waits for `ready` (the plane drawn), and one to a cell not
 * drawn yet waits for the content to grow it in.
 */
export function useScroller({
	viewport,
	content,
	follow,
	scroll,
	applied,
	ready,
	onApplied,
}: {
	viewport: RefObject<HTMLElement | null>;
	content: RefObject<HTMLElement | null>;
	follow: Follow;
	scroll: ScrollCommand | null;
	applied: string | null;
	ready: boolean;
	onApplied: (seq: string) => void;
}): void {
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

	useEffect(() => {
		const vp = viewport.current;
		if (!scroll || scroll.seq === applied || !ready || !vp) return;
		let done = false;
		const attempt = () => {
			if (done || !applyScroll(vp, scroll)) return false;
			done = true;
			onApplied(scroll.seq);
			return true;
		};
		if (attempt() || !content.current) return;
		const grew = new ResizeObserver(() => {
			if (attempt()) grew.disconnect();
		});
		grew.observe(content.current);
		return () => grew.disconnect();
	}, [scroll, applied, ready, viewport, content, onApplied]);
}

/** The Scrollbar mixin on the PlaneRef at `path`: its commands, and with `on` its event and read. */
export function useScrollbar(
	path: Path,
	viewport: RefObject<HTMLElement | null>,
	content: RefObject<HTMLElement | null>,
	{ on, ready }: { on: boolean; ready: boolean },
): void {
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const onApplied = useCallback((seq: string) => markScrolled(path, seq), [path.join("\0")]);
	useScroller({
		viewport,
		content,
		follow: usePlaneFollow(path),
		scroll: usePlaneCommand(path),
		applied: usePlaneScrolled(path),
		ready,
		onApplied,
	});

	const key = path.join("\0");
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	useEffect(() => {
		const vp = viewport.current;
		if (!on || !vp) return;
		let timer: ReturnType<typeof setTimeout> | null = null;
		let last = 0;
		const report = () => {
			timer = null;
			last = Date.now();
			const state = scrollOf(vp);
			keepScroll(path, state);
			emitPlane(path, "scroll", state);
		};
		const onScroll = () => {
			if (timer !== null) return;
			const wait = Math.max(0, SCROLL_THROTTLE_MS - (Date.now() - last));
			timer = setTimeout(report, wait);
		};
		vp.addEventListener("scroll", onScroll, { passive: true });
		return () => {
			vp.removeEventListener("scroll", onScroll);
			if (timer !== null) clearTimeout(timer);
		};
	}, [on, key, viewport]);
}
