// Viewport: the prog reads and drives the slot's scroll and hears its size.
// The UI half of the category (../ref.ts, names in ../wire.ts); the viewport
// is the slot's (../../slot/host.ts).
//
//   viewport.follow     command {mode}: "bottom" keeps the body at its end as
//                       it grows. The person scrolling up pauses it, coming
//                       back to the end resumes it. The pause is the browser's
//   viewport.scroll_to  command {to: top|bottom|cell, cell?, smooth, seq}:
//                       one shot, applied once per new seq; the seq applied
//                       last is kept on the node too, so a remount or the
//                       same command landing again moves nothing
//   viewport.scrolled   report {top, height, max, first?}, throttled, while
//                       `viewport.scroll.enabled`; {top, height, max} is kept
//                       for the prog's `viewport.scroll` read. A List adds
//                       `first`, the first id its window held when it
//                       scrolled, so the prog drops a report sent before its
//                       last slide landed
//   viewport.resized    report {w, h} while `viewport.screen.enabled`; kept
//                       for the `viewport.size` read
//
// Growth is heard with a ResizeObserver on the plane's content and on the
// viewport itself (a slot made shorter is growth too). A scroll that moves
// the body down never pauses: only a move up does, so a smooth scroll to the
// end, or the browser clamping the top when content shrinks, keeps following.
//
// Commands apply whatever the switches say: a prog that sends one means it.
//
// Built in for a List, not a prop: the first cell in view stays where it was
// as ids land or leave above it (`useKeepView`), so the prog's window slides
// under the reader without moving what they read.

import type { Path } from "@nustackdev/ui-core";
import { type RefObject, useCallback, useEffect, useLayoutEffect, useRef } from "react";
import { firstListId } from "../../core/lists";
import {
	emitPlane,
	type Follow,
	keepScroll,
	keepSize,
	markApplied,
	type ScrollCommand,
	type ScrollState,
	usePlaneApplied,
	usePlaneCommand,
	usePlaneFollow,
} from "../ref";
import { VIEWPORT } from "../wire";

/** Within this many px of the end reads as at the end: subpixel rounding, zoom. */
const AT_END_SLACK = 2;

/** At most one `viewport.scrolled` report per this many ms; the last position always goes. */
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

/**
 * Viewport on the PlaneRef at `path`: its commands always, and with `scroll`
 * its report and read. `list`: the PlaneRef is a List, so its report names
 * the first id it holds.
 */
export function useScroll(
	path: Path,
	viewport: RefObject<HTMLElement | null>,
	content: RefObject<HTMLElement | null>,
	{ scroll, ready, list = false }: { scroll: boolean; ready: boolean; list?: boolean },
): void {
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const onApplied = useCallback((seq: string) => markApplied(path, seq), [path.join("\0")]);
	useScroller({
		viewport,
		content,
		follow: usePlaneFollow(path),
		scroll: usePlaneCommand(path),
		applied: usePlaneApplied(path),
		ready,
		onApplied,
	});

	const key = path.join("\0");
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	useEffect(() => {
		const vp = viewport.current;
		if (!scroll || !vp) return;
		let timer: ReturnType<typeof setTimeout> | null = null;
		let last = 0;
		const report = () => {
			timer = null;
			last = Date.now();
			const state = scrollOf(vp);
			keepScroll(path, state);
			emitPlane(path, VIEWPORT.scrolled, list ? { ...state, first: firstListId(path) } : state);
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
	}, [scroll, list, key, viewport]);
}

/** Viewport's screen on the PlaneRef at `path`, while `on`: its size report and read. */
export function useScreen(path: Path, viewport: RefObject<HTMLElement | null>, on: boolean): void {
	const key = path.join("\0");
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	useEffect(() => {
		const vp = viewport.current;
		if (!on || !vp || typeof ResizeObserver === "undefined") return;
		let w = -1;
		let h = -1;
		const report = () => {
			const nw = Math.round(vp.clientWidth);
			const nh = Math.round(vp.clientHeight);
			if (nw === w && nh === h) return;
			w = nw;
			h = nh;
			keepSize(path, { w, h });
			emitPlane(path, VIEWPORT.resized, { w, h });
		};
		const seen = new ResizeObserver(report);
		seen.observe(vp);
		report();
		return () => seen.disconnect();
	}, [on, key, viewport]);
}

/** The first cell in view in `vp`, and how far below the viewport's top it sits. */
function firstInView(vp: HTMLElement): { id: string; top: number } | null {
	const top = vp.getBoundingClientRect().top;
	for (const el of vp.querySelectorAll<HTMLElement>("[data-cell]")) {
		const box = el.getBoundingClientRect();
		if (box.bottom > top) return { id: el.dataset.cell ?? "", top: box.top - top };
	}
	return null;
}

/**
 * A List's view, while `on`: the first cell in view stays where it is when
 * the ids move, whether ids land above it, leave above it or the window
 * slides. O(cells drawn) per change and per scrolled frame.
 */
export function useKeepView(
	viewport: RefObject<HTMLElement | null>,
	ids: readonly string[],
	on: boolean,
): void {
	const anchor = useRef<{ id: string; top: number } | null>(null);
	useEffect(() => {
		const vp = viewport.current;
		if (!on || !vp) return;
		let frame = 0;
		const note = () => {
			frame = 0;
			anchor.current = firstInView(vp);
		};
		const onScroll = () => {
			if (!frame) frame = requestAnimationFrame(note);
		};
		note();
		vp.addEventListener("scroll", onScroll, { passive: true });
		return () => {
			if (frame) cancelAnimationFrame(frame);
			vp.removeEventListener("scroll", onScroll);
		};
	}, [on, viewport]);
	// biome-ignore lint/correctness/useExhaustiveDependencies: runs once per move of the ids.
	useLayoutEffect(() => {
		const vp = viewport.current;
		if (!on || !vp) return;
		const was = anchor.current;
		if (was?.id) {
			const el = [...vp.querySelectorAll<HTMLElement>("[data-cell]")].find(
				(cell) => cell.dataset.cell === was.id,
			);
			if (el) {
				const now = el.getBoundingClientRect().top - vp.getBoundingClientRect().top;
				if (now !== was.top) vp.scrollTop += now - was.top;
			}
		}
		anchor.current = firstInView(vp);
	}, [ids]);
}
