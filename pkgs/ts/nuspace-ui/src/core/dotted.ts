// Whether the sidebar shows dot-named planes: per device, like the theme.
//
// A plane whose name starts with `.` (a service plane: `.init`, `.searches`)
// is hidden in the sidebar only; everywhere else its name is an ordinary
// one. The feed still sends it, and the sidebar leaves it out unless this
// says to show it (../sidebar/types.ts `withoutDotted`). Hidden by default.
// The switch is in the sidebar's footer (../sidebar/SidebarFooter.tsx).
//
// Stored in localStorage, read once at load; storage that throws leaves the
// choice for the session only.

import { useSyncExternalStore } from "react";

const KEY = "nuspace.dotted";

const subscribers = new Set<() => void>();

function stored(): boolean {
	try {
		return window.localStorage.getItem(KEY) === "shown";
	} catch {
		return false;
	}
}

let current = stored();

/** Whether dot-named planes show in the sidebar now. */
export function getShowDotted(): boolean {
	return current;
}

export function setShowDotted(show: boolean): void {
	if (show === current) return;
	current = show;
	try {
		if (show) window.localStorage.setItem(KEY, "shown");
		else window.localStorage.removeItem(KEY);
	} catch {
		// Not persisted; the session still honours it.
	}
	for (const cb of subscribers) cb();
}

export function toggleShowDotted(): void {
	setShowDotted(!current);
}

function subscribe(cb: () => void): () => void {
	subscribers.add(cb);
	return () => subscribers.delete(cb);
}

/** Whether dot-named planes show in the sidebar, re-rendering on a change. */
export function useShowDotted(): boolean {
	return useSyncExternalStore(subscribe, getShowDotted, getShowDotted);
}
