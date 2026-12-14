// Which ids each slot shows: the subscription that feeds every CellFrame.
//
// A frame registers its id under its slot and plane as it mounts and lets go
// as it unmounts (`useShown`). What moved goes to the server as ShellRef
// `slot.shown {slot, plane, show, hide}` (../slot/shown.ts), one per slot and
// plane per flush, debounced, so a plane drawing a hundred frames in one
// commit sends one event. A change, never the list: `show` what is counted
// and not sent yet, `hide` what was sent and is no longer counted, so an id
// mounted and unmounted inside one flush is in neither. One event name, so
// the server handles them in order and a hide never overtakes its show. The
// server feeds exactly the ids shown: node, name, source, status. Not shown
// means not sent, so a plane with 10k children costs what it shows.
//
// Counted, not set: two frames of one id in one slot keep it shown until both
// go. What the store keeps for a frame (its status, its gone mark, a cell's
// row) goes with its hide (../space/store.ts `releaseShown`).
//
// A flush the server does not listen to yet keeps what it owes and runs again
// on the next watch change. A new session (the server starting to watch
// `slot.shown` again) has heard nothing: every counted id goes again as
// `show`.

import type { Path } from "@nustackdev/ui-core";
import { isWatched } from "@nustackdev/ui-kit";
import { useEffect } from "react";
import { onWatches } from "../core/watched";
import { sendShell } from "../slot/shown";
import { holdShown, releaseShown, releaseSlot } from "../space/store";

/** How long registrations gather before they go, in ms. */
export const SHOWN_DEBOUNCE_MS = 30;

const EVENT = "slot.shown";

type ByPlane<T> = Map<string, Map<string, T>>;

/** Frames per id, per slot, per plane. */
const counts = new Map<string, ByPlane<number>>();
/** The ids shown to the server, per slot, per plane. */
const sent = new Map<string, Map<string, Set<string>>>();
/** The ids that moved since the last flush, per slot, per plane. */
const dirty = new Map<string, Map<string, Set<string>>>();
/** Where each slot's ShellRef sits. */
const shells = new Map<string, Path>();
let timer: ReturnType<typeof setTimeout> | null = null;

function inner<V>(outer: Map<string, Map<string, V>>, key: string): Map<string, V> {
	let got = outer.get(key);
	if (!got) {
		got = new Map();
		outer.set(key, got);
	}
	return got;
}

function idsOf(outer: Map<string, Map<string, Set<string>>>, slot: string, plane: string) {
	const planes = inner(outer, slot);
	let ids = planes.get(plane);
	if (!ids) {
		ids = new Set();
		planes.set(plane, ids);
	}
	return ids;
}

function counted(slot: string, plane: string, id: string): boolean {
	return (counts.get(slot)?.get(plane)?.get(id) ?? 0) > 0;
}

/** Whether slot `slot` counts `id` under any plane. */
function countedAnywhere(slot: string, id: string): boolean {
	for (const ids of counts.get(slot)?.values() ?? []) if ((ids.get(id) ?? 0) > 0) return true;
	return false;
}

/** Send what moved in every slot whose server listens. */
export function flushShown(): void {
	if (timer !== null) clearTimeout(timer);
	timer = null;
	for (const [slot, planes] of dirty) {
		const shell = shells.get(slot);
		if (!shell || !isWatched(shell, EVENT)) continue;
		for (const [plane, ids] of planes) {
			const held = idsOf(sent, slot, plane);
			const show: string[] = [];
			const hide: string[] = [];
			for (const id of ids) {
				const now = counted(slot, plane, id);
				if (now && !held.has(id)) show.push(id);
				else if (!now && held.has(id)) hide.push(id);
			}
			for (const id of show) held.add(id);
			for (const id of hide) held.delete(id);
			if (show.length || hide.length) sendShell(shell, EVENT, { slot, plane, show, hide });
			// What no frame of the slot holds any more lets its data go.
			for (const id of ids) {
				if (!held.has(id) && !countedAnywhere(slot, id) && !sentAnywhere(slot, id))
					releaseShown(slot, id);
			}
			if (!held.size) sent.get(slot)?.delete(plane);
			const left = counts.get(slot)?.get(plane);
			if (left && !left.size) counts.get(slot)?.delete(plane);
		}
		dirty.delete(slot);
		if (!counts.get(slot)?.size && !sent.get(slot)?.size) {
			counts.delete(slot);
			sent.delete(slot);
		}
	}
}

function sentAnywhere(slot: string, id: string): boolean {
	for (const ids of sent.get(slot)?.values() ?? []) if (ids.has(id)) return true;
	return false;
}

function touch(slot: string, plane: string, id: string): void {
	idsOf(dirty, slot, plane).add(id);
	if (timer === null) timer = setTimeout(flushShown, SHOWN_DEBOUNCE_MS);
}

/** Show `id` of `plane` in `slot`, on the ShellRef at `shell`. Returns the let go. */
export function showId(shell: Path, slot: string, plane: string, id: string): () => void {
	shells.set(slot, shell);
	const ids = inner(inner(counts, slot), plane);
	ids.set(id, (ids.get(id) ?? 0) + 1);
	holdShown(slot, id);
	touch(slot, plane, id);
	return () => {
		const now = counts.get(slot)?.get(plane);
		// The slot closed first (`forgetShown`): nothing is owed for it.
		if (!now) return;
		const n = (now.get(id) ?? 0) - 1;
		if (n > 0) now.set(id, n);
		else now.delete(id);
		touch(slot, plane, id);
	};
}

/** Keep `id` of `plane` shown in `slot` while the caller is mounted. */
export function useShown(shell: Path, slot: string, plane: string, id: string): void {
	const key = JSON.stringify(shell);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the shell is compared by value.
	useEffect(() => showId(shell, slot, plane, id), [key, slot, plane, id]);
}

/** Slot `slot` closed: nothing it showed is owed or kept. */
export function forgetShown(slot: string): void {
	sent.delete(slot);
	dirty.delete(slot);
	counts.delete(slot);
	shells.delete(slot);
	releaseSlot(slot);
}

/** Forget what was sent: a new session has heard nothing. Every counted id goes again. */
export function resendShown(): void {
	sent.clear();
	for (const [slot, planes] of counts) {
		for (const [plane, ids] of planes) for (const id of ids.keys()) touch(slot, plane, id);
	}
	flushShown();
}

// The server starting to watch `slot.shown` (a first session, or a
// reconnect's new one) has heard nothing yet: every counted id goes again.
// Any other watch change retries what a flush could not send.
let watched = false;
onWatches(() => {
	const shell = shells.values().next().value;
	const now = shell ? isWatched(shell, EVENT) : false;
	if (now && !watched) resendShown();
	else if (dirty.size) flushShown();
	watched = now;
});
