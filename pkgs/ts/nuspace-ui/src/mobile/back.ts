// The header's back (./Header.tsx): whether the entry the tab is on has an
// entry of this page under it, one the app itself moved from.
//
// The browser does not say. Its history length counts entries of other sites
// and entries ahead of this one, and a deep link or a fresh load stands on an
// entry with nothing of the app under it. So the page keeps its own trail:
// the entries it has stood on since it loaded, and where it is along them. A
// push adds one after where it stands (dropping what was ahead, as the
// browser does), a replace swaps the one it stands on, a back or forward
// lands on the neighbour it matches. Back shows when the trail has an entry
// under the one it stands on.
//
// A pop it cannot place (a jump of many entries past what it saw, an entry
// from before a reload) starts the trail over there: back hides until the
// next push. Erring that way leaves the browser's own back, never a ‹ that
// leaves the app.
//
// One trail for the whole page, started once by the shell (`trackBack`). The
// trail's steps are plain functions (`stepTrail`); only the store holds it.

import { type Entry, History, type Move } from "@nustackdev/ui-kit";
import { useSyncExternalStore } from "react";

/** An entry as the trail compares it: its url and its state. */
type Stop = Pick<Entry, "url" | "state">;

/** The entries the page has stood on, oldest first, and where it stands. */
export type Trail = { stops: readonly Stop[]; at: number };

/** The same entry: the same url and the same state. */
function sameStop(a: Stop, b: Stop): boolean {
	return a.url === b.url && JSON.stringify(a.state ?? null) === JSON.stringify(b.state ?? null);
}

/** A trail standing on `entry` alone: a fresh load. */
export function startTrail(entry: Stop): Trail {
	return { stops: [{ url: entry.url, state: entry.state }], at: 0 };
}

/**
 * The trail after `move`. A pop lands on the nearest entry it matches, the
 * one under before the one ahead; one it matches nowhere starts it over.
 */
export function stepTrail(trail: Trail, move: Pick<Move, "kind" | "entry">): Trail {
	const { stops, at } = trail;
	const stop = { url: move.entry.url, state: move.entry.state };
	if (move.kind === "push") return { stops: [...stops.slice(0, at + 1), stop], at: at + 1 };
	if (move.kind === "replace") return { stops: stops.map((s, i) => (i === at ? stop : s)), at };
	for (let d = 1; d < stops.length; d++) {
		if (at - d >= 0 && sameStop(stops[at - d], stop)) return { stops, at: at - d };
		if (at + d < stops.length && sameStop(stops[at + d], stop)) return { stops, at: at + d };
	}
	return startTrail(stop);
}

/** Whether the trail has an entry under the one it stands on. */
export function canGoBack(trail: Trail): boolean {
	return trail.at > 0;
}

let trail: Trail | null = null;
let unlisten: (() => void) | null = null;
const subscribers = new Set<() => void>();

/** Start the page's trail where the tab stands. Once a page: later calls do nothing. */
export function trackBack(): void {
	if (unlisten) return;
	trail = startTrail(History.current());
	unlisten = History.subscribe((move) => {
		const was = trail ?? startTrail(move.previous);
		trail = stepTrail(was, move);
		if (canGoBack(trail) !== canGoBack(was)) for (const cb of [...subscribers]) cb();
	});
}

function subscribe(cb: () => void): () => void {
	subscribers.add(cb);
	return () => subscribers.delete(cb);
}

const readBack = () => (trail ? canGoBack(trail) : false);

/** Whether the header offers back, re-rendering as that changes. */
export function useCanGoBack(): boolean {
	return useSyncExternalStore(subscribe, readBack, readBack);
}

/** Back one entry: the one under, which the trail says is the app's. */
export function goBack(): void {
	History.back();
}
