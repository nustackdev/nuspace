// Tail: newest last, older on scroll up. The UI half of the mixin (../ref.ts),
// on top of List: the prog paints the window it shows as `cells` and says
// `more` while there is older; the browser asks for it.
//
//   near_start  sent when the slot's viewport (../../slot/host.ts) is
//               scrolled within `NEAR_START_PX` of its top while there is
//               more, once per window: a new first id may ask again
//   prepend     older cells landing above keep what was on screen where it
//               was: the viewport moves down by what grew above
//   more        a quiet line over the cells while there is older to show
//               (./TailMore in ../PlaneRef.tsx)

import type { Path } from "@nustackdev/ui-core";
import { type RefObject, useEffect, useLayoutEffect, useRef } from "react";
import { emitPlane } from "../ref";

/** How near the top, in px, asks for older. */
export const NEAR_START_PX = 200;

/** The Tail mixin on the PlaneRef at `path`, while `on`: `ids` is the window shown. */
export function useTail(
	path: Path,
	viewport: RefObject<HTMLElement | null>,
	ids: readonly string[],
	{ on, more }: { on: boolean; more: boolean },
): void {
	const key = path.join("\0");
	const first = ids[0] ?? "";

	// Asked once per window: a new first id (older landed) may ask again.
	const asked = useRef("");
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	useEffect(() => {
		const vp = viewport.current;
		if (!on || !more || !vp) return;
		const check = () => {
			if (asked.current === first || vp.scrollTop > NEAR_START_PX) return;
			asked.current = first;
			emitPlane(path, "near_start", {});
		};
		check();
		vp.addEventListener("scroll", check, { passive: true });
		return () => vp.removeEventListener("scroll", check);
	}, [on, more, first, key, viewport]);

	// Older cells landing above keep the view where it was.
	const before = useRef<{ first: string; height: number }>({ first: "", height: 0 });
	useLayoutEffect(() => {
		const vp = viewport.current;
		if (!vp) return;
		const was = before.current;
		if (on && was.first && first !== was.first && ids.includes(was.first)) {
			vp.scrollTop += vp.scrollHeight - was.height;
		}
		before.current = { first, height: vp.scrollHeight };
	});
}
