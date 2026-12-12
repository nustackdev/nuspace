// The viewer a slot is told to use instead of the rule (./viewer.ts): this
// tab's, in memory, by slot id. Open in explorer on a broken plane sets it;
// it rides the slot's record to the server in `slots.open` (./shown.ts), so
// nav runs nothing for an explorer slot. Closing the slot forgets it.

import { useSyncExternalStore } from "react";
import type { SlotId } from "./id";
import type { ViewerOverride } from "./viewer";

let overrides: Readonly<Record<SlotId, ViewerOverride>> = {};
const listeners = new Set<() => void>();

function subscribe(cb: () => void): () => void {
	listeners.add(cb);
	return () => listeners.delete(cb);
}

/** Set slot `slot`'s viewer, "" for the rule again. */
export function setSlotViewer(slot: SlotId, viewer: ViewerOverride): void {
	if ((overrides[slot] ?? "") === viewer) return;
	const next = { ...overrides };
	if (viewer) next[slot] = viewer;
	else delete next[slot];
	overrides = next;
	for (const cb of listeners) cb();
}

/** Every override, by slot. */
export function useSlotViewers(): Readonly<Record<SlotId, ViewerOverride>> {
	return useSyncExternalStore(
		subscribe,
		() => overrides,
		() => overrides,
	);
}

/** Slot `slot`'s override, "" for the rule. */
export function useSlotViewer(slot: SlotId): ViewerOverride {
	return useSlotViewers()[slot] ?? "";
}

/** Forget every slot's override not in `open`. */
export function forgetSlotViewers(open: readonly SlotId[]): void {
	const gone = Object.keys(overrides).filter((id) => !open.includes(id));
	for (const id of gone) setSlotViewer(id, "");
}
