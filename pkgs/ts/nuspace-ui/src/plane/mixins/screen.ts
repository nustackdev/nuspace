// Screen: how big the plane's body is on screen. The UI half of the mixin
// (../ref.ts): a ResizeObserver on the slot's viewport (../../slot/host.ts)
// sends `size {w, h}` when it moves, and keeps it for the prog's `size`
// read. Only while the prog names the cap; the event only while it listens.

import type { Path } from "@nustackdev/ui-core";
import { type RefObject, useEffect } from "react";
import { emitPlane, keepSize } from "../ref";

/** The Screen mixin on the PlaneRef at `path`, while `on`. */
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
			emitPlane(path, "size", { w, h });
		};
		const seen = new ResizeObserver(report);
		seen.observe(vp);
		report();
		return () => seen.disconnect();
	}, [on, key, viewport]);
}
