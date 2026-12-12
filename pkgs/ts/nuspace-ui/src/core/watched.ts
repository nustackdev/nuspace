// Whether the server watches an event, as something a render can follow.
//
// The kit keeps its watch table outside the store's state, so nothing
// re-renders when a `watch` lands. A surface that must send once the server
// listens (the slots a tab opens, the ids a slot shows) has to hear it: the
// socket tells this module of every watch frame it dispatched
// (`heardWatches`), and `useWatched` reads the table again then.

import { type Frame, OPS, type Path } from "@nustackdev/ui-core";
import { isWatched } from "@nustackdev/ui-kit";
import { useCallback, useSyncExternalStore } from "react";

const listeners = new Set<() => void>();

function subscribe(cb: () => void): () => void {
	listeners.add(cb);
	return () => listeners.delete(cb);
}

/** Call `cb` whenever the watch table may have moved. Returns the unsubscribe. */
export function onWatches(cb: () => void): () => void {
	return subscribe(cb);
}

/** The watch table may have moved: a watch frame landed, or a new socket cleared it. */
export function heardWatches(frame?: Frame): void {
	if (frame && frame.op !== OPS.watch && frame.op !== OPS.unwatch) return;
	for (const cb of listeners) cb();
}

/** Whether the server watches `event` on `path`, re-rendering when that changes. */
export function useWatched(path: Path | null, event: string): boolean {
	const key = path ? JSON.stringify(path) : "";
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const read = useCallback(() => (path ? isWatched(path, event) : false), [key, event]);
	return useSyncExternalStore(subscribe, read, read);
}
