// A plane's side rails as this browser keeps them: how wide each is and
// whether it is folded to its edge. Browser state per plane, kept in
// localStorage, never in the store (the layout says which cells sit in a
// rail; how the rail looks here is this device's).
//
// A rail nobody folded or unfolded follows its place: folded where the pane
// is narrow (`NARROW`), open elsewhere. Once folded or unfolded by hand it
// stays so, wherever the plane shows.

import { readStored, writeStored } from "@nustackdev/ui-kit";
import type { RefObject } from "react";
import { createContext, useEffect, useState, useSyncExternalStore } from "react";

export type RailSide = "left" | "right";

/** A rail's width bounds and its width before anyone resized it, px. */
export const RAIL_WIDTH = { MIN: 200, DEFAULT: 280, MAX: 520 } as const;

/** Under this pane width, px, a rail nobody unfolded starts folded. */
export const NARROW = 720;

const KEY = "nuspace.rails";

/** What is kept of one rail: set by hand only. */
type Kept = { width?: number; folded?: boolean };

type Store = Record<string, Partial<Record<RailSide, Kept>>>;

function load(): Store {
	try {
		const raw = JSON.parse(readStored(KEY) ?? "{}");
		return raw && typeof raw === "object" && !Array.isArray(raw) ? (raw as Store) : {};
	} catch {
		return {};
	}
}

let store: Store | null = null;
const listeners = new Set<() => void>();

function current(): Store {
	store ??= load();
	return store;
}

function subscribe(l: () => void): () => void {
	listeners.add(l);
	return () => listeners.delete(l);
}

/** A width inside the bounds. */
export function clampRail(width: number): number {
	return Math.round(Math.min(RAIL_WIDTH.MAX, Math.max(RAIL_WIDTH.MIN, width)));
}

/** How a rail shows: its width, and whether it is folded, `narrow` saying where it is. */
export type Rail = { width: number; folded: boolean };

/** What a kept rail reads as in a pane that is `narrow` or not. */
export function railOf(kept: Kept | undefined, narrow: boolean): Rail {
	return {
		width: clampRail(kept?.width ?? RAIL_WIDTH.DEFAULT),
		folded: kept?.folded ?? narrow,
	};
}

/** Keep `patch` for `plane`'s `side` rail. */
export function setRail(plane: string, side: RailSide, patch: Kept): void {
	const all = current();
	const was = all[plane]?.[side] ?? {};
	store = { ...all, [plane]: { ...all[plane], [side]: { ...was, ...patch } } };
	writeStored(KEY, JSON.stringify(store));
	for (const l of listeners) l();
}

/** How `plane`'s `side` rail shows here. */
export function useRail(plane: string, side: RailSide, narrow: boolean): Rail {
	const kept = useSyncExternalStore(subscribe, () => current()[plane]?.[side]);
	return railOf(kept, narrow);
}

/** For tests: forget what was kept, and read storage again. */
export function resetRails(): void {
	store = null;
	for (const l of listeners) l();
}

/** Whether the pane a plane is drawn in is narrow: set by the pane, read by its rails. */
export const NarrowPane = createContext(false);

/** Whether `ref`'s element is narrower than `NARROW`, as it resizes. */
export function useNarrow(ref: RefObject<HTMLElement | null>): boolean {
	const [narrow, setNarrow] = useState(false);
	useEffect(() => {
		const el = ref.current;
		if (!el || typeof ResizeObserver === "undefined") return;
		const read = () => setNarrow(el.clientWidth > 0 && el.clientWidth < NARROW);
		read();
		const watch = new ResizeObserver(read);
		watch.observe(el);
		return () => watch.disconnect();
	}, [ref]);
	return narrow;
}
