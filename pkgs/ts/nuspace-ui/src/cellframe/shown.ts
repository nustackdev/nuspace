// Which ids each slot shows: the subscription that feeds every CellFrame.
//
// A frame registers its id under its slot as it mounts and lets go as it
// unmounts (`useShown`). The full list per slot goes to the server as one
// SpaceRef `shown {slot, ids}` (../space/ref.ts), debounced, so a plane
// drawing a hundred frames in one commit sends one list, and idempotent: a
// list the server already has is not sent again. The server keeps it on the
// slot and feeds exactly those ids: node, name, source, status. Not shown
// means not sent, so a plane with 10k children costs what it shows.
//
// Counted, not set: two frames of one id in one slot (a plane drawing a cell
// twice) keep it shown until both go. Sent again once the server starts
// watching `shown`, so a list made before its driver bound is not lost.

import { useEffect } from "react";
import { onWatches } from "../core/watched";
import { canSend, send } from "../space/ref";

/** How long registrations gather before the list goes, in ms. */
export const SHOWN_DEBOUNCE_MS = 30;

/** Frames per id, per slot. */
const counts = new Map<string, Map<string, number>>();
/** The list last sent per slot, as a key. */
const sent = new Map<string, string>();
const dirty = new Set<string>();
let timer: ReturnType<typeof setTimeout> | null = null;

/** The ids slot `slot` shows now, in the order they registered. */
export function shownIds(slot: string): string[] {
	return [...(counts.get(slot)?.keys() ?? [])];
}

/** Send every dirty slot's list that moved since it was last sent. */
export function flushShown(): void {
	if (timer !== null) clearTimeout(timer);
	timer = null;
	if (!canSend("shown")) return;
	for (const slot of dirty) {
		const ids = shownIds(slot);
		const key = JSON.stringify(ids);
		if (sent.get(slot) !== key) {
			send("shown", { slot, ids });
			sent.set(slot, key);
		}
		if (ids.length === 0) counts.delete(slot);
	}
	dirty.clear();
}

function touch(slot: string): void {
	dirty.add(slot);
	if (timer === null) timer = setTimeout(flushShown, SHOWN_DEBOUNCE_MS);
}

/** Show `id` in `slot`. Returns the let go. */
export function showId(slot: string, id: string): () => void {
	let ids = counts.get(slot);
	if (!ids) {
		ids = new Map();
		counts.set(slot, ids);
	}
	ids.set(id, (ids.get(id) ?? 0) + 1);
	touch(slot);
	return () => {
		const now = counts.get(slot);
		const n = (now?.get(id) ?? 0) - 1;
		if (now && n > 0) now.set(id, n);
		else now?.delete(id);
		touch(slot);
	};
}

/** Keep `id` shown in `slot` while the caller is mounted. */
export function useShown(slot: string, id: string): void {
	useEffect(() => showId(slot, id), [slot, id]);
}

/** Forget what was sent: a new session has heard nothing. Every slot goes again. */
export function resendShown(): void {
	sent.clear();
	for (const slot of counts.keys()) dirty.add(slot);
	flushShown();
}

// The server starting to watch `shown` (a first session, or a reconnect's
// new one) has heard nothing yet: every slot's list goes again.
let watched = false;
onWatches(() => {
	const now = canSend("shown");
	if (now && !watched) resendShown();
	watched = now;
});
