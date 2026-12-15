// Viewport's scroll: the prog drives the slot's scroller and reads where it
// is. The UI half of the category (../base/ref.ts, names in ../base/wire.ts);
// the viewport is the slot's (../../slot/host.ts).
//
//   viewport.scroll_to  command {to: top|bottom|cell, cell?, smooth, seq}:
//                       one shot, applied once per new seq; the seq applied
//                       last is kept on the node too, so a remount or the
//                       same command landing again moves nothing. A windowed
//                       List applies it through its list (./virtualize.ts),
//                       so a cell not mounted is reached too
//   viewport.scrolled   report {top, height, max}, throttled, while
//                       `viewport.scroll.enabled`; kept for the prog's
//                       `viewport.scroll` read
//
// Commands apply whatever the switches say: a prog that sends one means it.
// The rest of the category has its own module: ./follow.ts, ./screen.ts,
// ./virtualize.ts.

import type { Path } from "@nustackdev/ui-core";
import { type RefObject, useCallback, useEffect } from "react";
import {
	emitPlane,
	keepScroll,
	markApplied,
	type ScrollCommand,
	type ScrollState,
	usePlaneApplied,
	usePlaneCommand,
} from "../base/ref";
import { VIEWPORT } from "../base/wire";

/** At most one `viewport.scrolled` report per this many ms; the last position always goes. */
export const SCROLL_THROTTLE_MS = 100;

/** Applies one command to the viewport; false when it cannot yet. */
export type ApplyScroll = (vp: HTMLElement, cmd: ScrollCommand) => boolean;

function scrollTop(vp: HTMLElement, top: number, smooth: boolean): void {
	if (smooth && typeof vp.scrollTo === "function") vp.scrollTo({ top, behavior: "smooth" });
	else vp.scrollTop = top;
}

/**
 * Apply one command to the viewport. False when it cannot yet: the cell it
 * names is not drawn. Scrolls the viewport alone, never the strip around it.
 */
export const applyScroll: ApplyScroll = (vp, cmd) => {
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
};

/** Where the viewport is scrolled to, as the event and the read say it. */
export function scrollOf(vp: HTMLElement): ScrollState {
	return {
		top: vp.scrollTop,
		height: vp.clientHeight,
		max: Math.max(0, vp.scrollHeight - vp.clientHeight),
	};
}

/**
 * Each new one shot command once, through `apply`. A command waits for
 * `ready` (the plane drawn), and one that cannot apply yet (a cell not drawn)
 * is tried again as the content grows.
 */
export function useScrollCommands({
	viewport,
	content,
	scroll,
	applied,
	ready,
	onApplied,
	apply = applyScroll,
}: {
	viewport: RefObject<HTMLElement | null>;
	content: RefObject<HTMLElement | null>;
	scroll: ScrollCommand | null;
	applied: string | null;
	ready: boolean;
	onApplied: (seq: string) => void;
	apply?: ApplyScroll;
}): void {
	useEffect(() => {
		const vp = viewport.current;
		if (!scroll || scroll.seq === applied || !ready || !vp) return;
		let done = false;
		const attempt = () => {
			if (done || !apply(vp, scroll)) return false;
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
	}, [scroll, applied, ready, viewport, content, onApplied, apply]);
}

/** Viewport's scroll on the PlaneRef at `path`: its commands always, and with `scroll` its report and read. */
export function useScroll(
	path: Path,
	viewport: RefObject<HTMLElement | null>,
	content: RefObject<HTMLElement | null>,
	{ scroll, ready, apply }: { scroll: boolean; ready: boolean; apply?: ApplyScroll },
): void {
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const onApplied = useCallback((seq: string) => markApplied(path, seq), [path.join("\0")]);
	useScrollCommands({
		viewport,
		content,
		scroll: usePlaneCommand(path),
		applied: usePlaneApplied(path),
		ready,
		onApplied,
		apply,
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
			emitPlane(path, VIEWPORT.scrolled, state);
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
	}, [scroll, key, viewport]);
}
