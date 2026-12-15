// A plane's look: its title and its icon, for anything that names a plane
// it may not have open, a desk folder row first.
//
// Off the space store (../space/store.ts), where every surface names a node,
// so a rename shows in a desk folder the moment it lands anywhere. Each
// plane's entry and node are held while a reader shows it; one not landed
// yet, or gone, reads "Untitled".
//
// The browser tab names only the focused slot's plane (../shell/tab.ts).

import { useMemo } from "react";
import { useSpaceLooks } from "../space/store";

/** A plane's title and icon. `""` for none. */
export type PlaneLook = { title: string; icon: string };

/** What a plane is called with no title anywhere. */
export const UNTITLED = "Untitled";

/** The look of each of `planes`, off the space store. */
export function usePlaneLooks(planes: string[]): Record<string, PlaneLook> {
	const space = useSpaceLooks(planes);
	return useMemo(
		() =>
			Object.fromEntries(
				planes.map((id, i) => {
					const held = space[i];
					return [id, { title: held?.title || UNTITLED, icon: held?.title ? held.icon : "" }];
				}),
			),
		[planes, space],
	);
}

/** Plane `plane`'s look in `looks`, "Untitled" with no icon when it has none. */
export function lookOf(looks: Record<string, PlaneLook>, plane: string): PlaneLook {
	return looks[plane] ?? { title: UNTITLED, icon: "" };
}
