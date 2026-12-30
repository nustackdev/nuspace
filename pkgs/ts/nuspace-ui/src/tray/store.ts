// The tray of this browser, the same in all of its windows. It is in
// localStorage, read as the window opens and written on every change, and a
// change in another window comes in by the storage event. With storage off it
// lasts as long as the page.
//
// What is decided is in ./model.ts. Where a Cell goes that leaves the stage
// for the tray or the other way round is ../core/open.ts. The one rule kept
// here is that a Cell the stage shows is not in the tray (`useTrays`).

import { shownWindows, type TrayStackState, useTouch } from "@nustackdev/ui-kit";
import { useEffect, useMemo, useSyncExternalStore } from "react";
import { currentRoute, linksOf, useRoute } from "../core/router";
import type { Link, Look } from "../core/wire";
import {
	addTray,
	moveTray,
	NO_TRAYS,
	parseTrays,
	removeTray,
	retarget,
	type TrayState,
	withLook,
	withoutShown,
	withStack,
} from "./model";

// Not the "nuspace.tray" of 0.9, whose windows are of another space.
const KEY = "nuspace.trays";

const readers = new Set<() => void>();

function stored(): string | null {
	try {
		return window.localStorage.getItem(KEY);
	} catch {
		return null;
	}
}

let current: TrayState = parseTrays(stored());

function show(next: TrayState): void {
	current = next;
	for (const cb of [...readers]) cb();
}

function set(next: TrayState): void {
	if (next === current) return;
	try {
		window.localStorage.setItem(KEY, JSON.stringify(next));
	} catch {
		// Storage is off.
	}
	show(next);
}

// Another window wrote it, or cleared all there is.
window.addEventListener("storage", (e) => {
	if (e.key === KEY || e.key === null) show(parseTrays(e.key === null ? null : e.newValue));
});

/** The tray now. Not a hook: for a handler. */
export function getTrays(): TrayState {
	return current;
}

/** Whether it holds `cell`, its window open or not. */
export function inTray(cell: string): boolean {
	return current.order.includes(cell);
}

/** What the window of `cell` shows: the Cell, with its params. */
export function trayLink(cell: string): Link {
	return { cell, params: current.params[cell] ?? {} };
}

/** Open a window on `link`, in front. Whoever asks takes the Cell off the stage first. */
export function openTrayWindow(link: Link): void {
	set(addTray(current, link));
}

/** Take `cell` out of the tray. */
export function closeTrayWindow(cell: string): void {
	set(removeTray(current, cell));
}

/** The window of `from` shows `link` in place. */
export function retargetTray(from: string, link: Link): void {
	set(retarget(current, from, link));
}

/** `cell` goes right before `before` in the bar, null for last. */
export function moveInTray(cell: string, before: string | null): void {
	set(moveTray(current, cell, before));
}

/** Keep how `cell` looks, for the bar. */
export function keepLook(cell: string, look: Look): void {
	set(withLook(current, cell, look));
}

/** Take a change of the kit's stack, which was given what `useTrays` says. */
export function setTrayStack(next: TrayStackState): void {
	set(withStack(current, next, shownCells()));
}

function shownCells(): string[] {
	return linksOf(currentRoute()).map((link) => link.cell);
}

function subscribe(cb: () => void): () => void {
	readers.add(cb);
	return () => readers.delete(cb);
}

/**
 * The tray without what the stage of this window shows, which leaves it as it
 * comes there. Only a move of this stage takes it out: a Cell that another
 * window puts in the tray stays, and shows here once this stage moves on. A
 * touch device has no tray.
 */
export function useTrays(): TrayState {
	const touch = useTouch();
	const trays = useSyncExternalStore(subscribe, getTrays);
	const route = useRoute();
	// biome-ignore lint/correctness/useExhaustiveDependencies: what the stage shows is that of the route.
	useEffect(() => set(withoutShown(current, shownCells())), [route]);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the same.
	return useMemo(
		() => (touch ? NO_TRAYS : withoutShown(trays, shownCells())),
		[touch, trays, route],
	);
}

/** The Cells whose window is open. */
export function openWindows(trays: TrayState): string[] {
	return shownWindows(trays, new Set(trays.order));
}
