// Which viewer a slot draws its plane with: the rule, in one place.
//
// A plane that keeps the `web` class draws itself (its PlaneRef); any other
// is shown by the explorer, read-only. A slot may override it (`viewer` on
// its record: Open in explorer on a broken plane). The server's nav applies
// the same rule to decide which slots get a run, off the same data: the
// classes the space store holds (../space/store.ts).

import { drawsItself } from "../space/types";

/** The viewers a slot can hold. */
export type ViewerKind = "plane" | "explorer";

/** A slot's override: "" for the rule. */
export type ViewerOverride = ViewerKind | "";

/** The viewer for a slot whose record says `override` and whose plane keeps `classes`. */
export function viewerOf(override: ViewerOverride, node: { classes: string[] } | null): ViewerKind {
	if (override) return override;
	return drawsItself(node) ? "plane" : "explorer";
}
