// Browser-owned state, parked on the node it belongs to.
//
// Caret intent, block selection, the slash menu: all of it lives in one
// reserved prop, `local`.
//
// One prop and not many, for two reasons. The server merges an inbound write
// straight into props, so a flat spelling would put `selected` next to
// whatever the wire calls its fields and the first collision would be silent.
// And a single key is one `setProps` per edit, which copies one props object.
//
// Nothing sends this anywhere. `setProps` is local by construction -- it
// touches the store and never the socket -- which is exactly the rule the ui
// notes state: interaction state that no other Nu code reads does not go near
// python.

import type { Path } from "@nustackdev/ui-core";
import { nodeAt, tree, useNodeSelect } from "@nustackdev/ui-kit";

/** The reserved prop. Never written by the wire, never read by it. */
const LOCAL = "local";

/** The whole local bag as it is now. Not a hook: for a handler. */
export function readLocal<T>(path: Path, empty: T): T {
	return (nodeAt(path)?.props[LOCAL] as T | undefined) ?? empty;
}

/** The whole local bag. Re-renders on any change to it. */
export function useLocal<T>(path: Path, empty: T): T {
	return useNodeSelect(path, (n) => (n?.props[LOCAL] as T | undefined) ?? empty);
}

/** Merge into the local bag. A function form sees what is there now. */
export function patchLocal<T>(
	path: Path,
	empty: T,
	patch: Partial<T> | ((local: T) => Partial<T>),
): void {
	if (!nodeAt(path)) return;
	const current = readLocal(path, empty);
	const next = typeof patch === "function" ? (patch as (l: T) => Partial<T>)(current) : patch;
	// With nothing to change, nobody draws again.
	if (Object.keys(next).length === 0) return;
	tree.setProps(path, { [LOCAL]: { ...current, ...next } });
}
