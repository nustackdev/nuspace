// List's window: `cells` may be a run of core order, not all of it. The
// browser half of the List mixin's paging (../ref.ts); what a window holds
// and how it grows is the prog's policy, never decided here.
//
//   near_start  sent when the slot's viewport (../../slot/host.ts) is
//               scrolled within `NEAR_PX` of its top while `more_before`,
//               once per first id: a new first id may ask again
//   near_end    the same at the bottom while `more_after`, once per last id
//   prepend     ids landing above keep what was on screen where it was:
//               the viewport moves down by what grew above
//   sentinels   a quiet line at each end that has more past it
//               (./MoreLine in ../face.tsx)

import type { Path } from "@nustackdev/ui-core";
import { type RefObject, useEffect, useLayoutEffect, useRef } from "react";
import { emitPlane, type PlaneEvents } from "../ref";

/** How near an end, in px, asks for more past it. */
export const NEAR_PX = 200;

type Edge = "near_start" | "near_end";

/** How far the viewport sits from the end `edge` asks past. */
function gap(vp: HTMLElement, edge: Edge): number {
	return edge === "near_start" ? vp.scrollTop : vp.scrollHeight - vp.clientHeight - vp.scrollTop;
}

/** Send `edge` once per `id` (the id at that end) while `more` and the viewport is near it. */
function useNear(
	path: Path,
	viewport: RefObject<HTMLElement | null>,
	edge: Edge,
	id: string,
	more: boolean,
): void {
	const key = path.join("\0");
	const asked = useRef("");
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	useEffect(() => {
		const vp = viewport.current;
		if (!more || !vp) return;
		const check = () => {
			if (asked.current === id || gap(vp, edge) > NEAR_PX) return;
			asked.current = id;
			emitPlane(path, edge, {} as PlaneEvents[Edge]);
		};
		check();
		vp.addEventListener("scroll", check, { passive: true });
		return () => vp.removeEventListener("scroll", check);
	}, [more, id, key, viewport, edge]);
}

/** List's window on the PlaneRef at `path`, while `on`: `ids` the cells shown. */
export function useWindow(
	path: Path,
	viewport: RefObject<HTMLElement | null>,
	ids: readonly string[],
	{ on, before, after }: { on: boolean; before: boolean; after: boolean },
): void {
	const first = ids[0] ?? "";
	useNear(path, viewport, "near_start", first, on && before);
	useNear(path, viewport, "near_end", ids.at(-1) ?? "", on && after);

	// Ids landing above keep the view where it was.
	const was = useRef<{ first: string; height: number }>({ first: "", height: 0 });
	useLayoutEffect(() => {
		const vp = viewport.current;
		if (!vp) return;
		const { first: old, height } = was.current;
		if (on && old && first !== old && ids.includes(old)) {
			vp.scrollTop += vp.scrollHeight - height;
		}
		was.current = { first, height: vp.scrollHeight };
	});
}
