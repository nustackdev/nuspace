// Viewport's screen: `viewport.resized {w, h}` while
// `viewport.screen.enabled`, sent as the size lands and whenever it moves,
// kept on the node for the prog's `viewport.size` read.

import type { Path } from "@nustackdev/ui-core";
import { type RefObject, useEffect } from "react";
import { emitPlane, keepSize } from "../base/ref";
import { VIEWPORT } from "../base/wire";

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
