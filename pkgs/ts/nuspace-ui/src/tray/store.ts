// The tray of this device: the one store the tray layers, the open actions
// and the shown-planes report read.
//
// Per device, not per desk and not on the server: the whole stack state (the
// mode included) and the params per tray live in localStorage, read once at
// load and written on every change. A change in one browser tab reaches the
// others through the storage event, so every tab of the device shows the
// same tray. Storage that throws (private mode, disabled) leaves the tray
// for the session only.
//
// The decisions are ./model.ts, pure. This module only holds the current
// state, writes it and tells subscribers, the way ../core/theme.ts does, and
// runs the two rules that follow the stage and the space: a plane the stage
// shows leaves the tray (`useStageTrays`), and a plane the space's tree shows
// gone leaves the tray (`useDropMissingTrays`). Both only ever drop, so two
// tabs applying them to one shared state settle at once.
//
// Where a plane goes when it leaves the stage for the tray, or the tray for
// the stage, is ../core/open.ts: this store only holds the trays.

import type { Path } from "@nustackdev/ui-core";
import { shownWindows, type TrayStackState } from "@nustackdev/ui-kit";
import { useEffect, useMemo, useSyncExternalStore } from "react";
import { type Link, useRoutes } from "../core/router";
import type { TrayPlane } from "../core/shown";
import { usePlaneTree, usePlaneTreeLoaded } from "../sidebar/state";
import {
	addTray,
	goneFromTree,
	NO_TRAYS,
	parseTrays,
	removeTray,
	retarget,
	serializeTrays,
	TRAY_CAP,
	type TrayState,
	withoutMissing,
	withoutShown,
	withStack,
} from "./model";

const KEY = "nuspace.tray";

const subscribers = new Set<() => void>();

function stored(): string | null {
	try {
		return window.localStorage.getItem(KEY);
	} catch {
		return null;
	}
}

let current: TrayState = parseTrays(stored(), TRAY_CAP);

function set(next: TrayState): void {
	if (next === current) return;
	current = next;
	try {
		window.localStorage.setItem(KEY, serializeTrays(next));
	} catch {
		// Not persisted; the session still has it.
	}
	for (const cb of subscribers) cb();
}

/** Take another tab's write: the state it stored, already persisted there. */
function heard(e: StorageEvent): void {
	if (e.key !== KEY && e.key !== null) return;
	const next = parseTrays(e.key === null ? null : e.newValue, TRAY_CAP);
	current = next;
	for (const cb of subscribers) cb();
}

if (typeof window !== "undefined") window.addEventListener("storage", heard);

/** The trays now. Callable outside a render. */
export function getTrays(): TrayState {
	return current;
}

/**
 * Tray `link`: add it to the stack and open its window in front. A plane the
 * tray holds already opens its one tray in front, as it was, never a second.
 * Nothing leaves the stage here: ../core/open.ts takes the plane off it
 * first.
 */
export function trayPlane(link: Link): void {
	if (!link.plane) return;
	const held = current.params[link.plane];
	set(addTray(current, held ? { plane: link.plane, params: held } : link, TRAY_CAP));
}

/** Whether the tray holds `id`, its window open or not. */
export function inTray(id: string): boolean {
	return current.order.includes(id);
}

/** Close the tray `id` (its plane's id, and its pane's), quietly: a close, an expand, a plane gone. */
export function closeTrayPane(id: string): void {
	set(removeTray(current, id));
}

/** The link the tray `id` shows: its plane with its params. */
export function trayLink(id: string): Link {
	return { plane: id, params: current.params[id] ?? {} };
}

/** Point the tray `from` at `link` in place: a link followed in its pane. */
export function retargetTray(from: string, link: Link): void {
	set(retarget(current, from, link));
}

/** Drop every tray: the phone keeps none (../mobile/App.tsx). */
export function clearTrays(): void {
	set(NO_TRAYS);
}

/** Take the kit stack's change (its `onStateChange`). */
export function setTrayState(next: TrayStackState): void {
	set(withStack(current, next));
}

function subscribe(cb: () => void): () => void {
	subscribers.add(cb);
	return () => subscribers.delete(cb);
}

/** The trays, re-rendering on every change. */
export function useTrays(): TrayState {
	return useSyncExternalStore(subscribe, getTrays, getTrays);
}

/**
 * Keep the one-place rule while mounted: a plane the stage starts showing (a
 * navigation, an open, a drop, back) leaves the tray. Returns the trays
 * without the planes the stage shows, so the render before the store catches
 * up never mounts a plane's pane twice. Only a change of this tab's stage
 * drops a tray: one another tab trays stays, and this tab draws it once its
 * stage moves on. Each shell's tray layer runs it.
 */
export function useStageTrays(): TrayState {
	const trays = useTrays();
	const routes = useRoutes();
	const routesKey = routes.join("\n");
	// biome-ignore lint/correctness/useExhaustiveDependencies: the routes are compared by their key.
	useEffect(() => set(withoutShown(current, routes)), [routesKey]);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the routes are compared by their key.
	return useMemo(() => withoutShown(trays, routes), [trays, routesKey]);
}

/**
 * The trays whose tray pane is open, with their planes and params: the ones
 * that show a pane, for the shown-planes report (../core/shown.ts).
 */
export function useOpenTrays(): TrayPlane[] {
	const trays = useStageTrays();
	return shownWindows(trays, new Set(trays.order)).map((plane) => ({
		pane: plane,
		plane,
		params: trays.params[plane] ?? {},
	}));
}

/** The branch each plane was last seen in, off every tree this tab has heard. */
const seenIn = new Map<string, string>();

/**
 * Drop the trays of planes the space no longer has, each time its tree
 * lands: a shut tray shows no pane to notice a delete. Only a plane the tree
 * shows gone (`goneFromTree`), never one only out of it: the tree holds the
 * open branches alone, so a parent folded, or opened in a tab where its
 * branch is folded, leaves its children out, trays and all. Only on a tree
 * change, never on a tray's: a plane made a moment ago may tray before its
 * row lands.
 */
export function useDropMissingTrays(sidebar: Path | null): void {
	const tree = usePlaneTree(sidebar);
	const loaded = usePlaneTreeLoaded(sidebar);
	useEffect(() => {
		if (!loaded) return;
		for (const id in tree) seenIn.set(id, tree[id].parent);
		set(withoutMissing(current, (id) => !goneFromTree(tree, id, seenIn.get(id))));
	}, [loaded, tree]);
}
