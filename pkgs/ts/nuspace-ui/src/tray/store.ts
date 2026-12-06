// The tray of this device: the one store the tray layers, the open actions
// and the shown-planes report read.
//
// Per device, not per desk and not on the server: the whole stack state (the
// mode included), the params per tray and the plane of each tray opened again
// live in localStorage, read once at
// load and written on every change. A change in one browser tab reaches the
// others through the storage event, so every tab of the device shows the
// same tray. Storage that throws (private mode, disabled) leaves the tray
// for the session only.
//
// The decisions are ./model.ts, pure. This module only holds the current
// state, writes it and tells subscribers, the way ../core/theme.ts does, and
// runs the two rules that follow the stage and the space: a plane the stage
// shows shuts its first tray, locked (`useLockedTrays`), and a plane the space
// no longer has leaves the tray (`useDropMissingTrays`). Both only ever shut
// or drop, so two tabs applying them to one shared state settle at once.

import type { Path } from "@nustackdev/ui-core";
import { type TrayStackState, touchDevice } from "@nustackdev/ui-kit";
import { useEffect, useMemo, useSyncExternalStore } from "react";
import {
	closeItem,
	closePane,
	currentRoute,
	type Link,
	openPlane,
	planeLinkOf,
	useRoutes,
} from "../core/router";
import type { TrayPlane } from "../core/shown";
import { usePlaneTree, usePlaneTreeLoaded } from "../sidebar/state";
import {
	addTray,
	addTrayAgain,
	mintTrayId,
	openTrayPlanes,
	parseTrays,
	planeOfTray,
	removeTray,
	type StageMove,
	serializeTrays,
	shutShown,
	stageTrayMove,
	type TrayState,
	withoutMissing,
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

let current: TrayState = parseTrays(stored());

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
	const next = parseTrays(e.key === null ? null : e.newValue);
	current = next;
	for (const cb of subscribers) cb();
}

if (typeof window !== "undefined") window.addEventListener("storage", heard);

/** The trays now. Callable outside a render. */
export function getTrays(): TrayState {
	return current;
}

/** The home plane, "" while the roles are unknown. */
function homePlane(): string {
	return planeLinkOf("/")?.plane ?? "";
}

/** Tray `link` after taking its plane off the stage by `move`: it opens unlocked. */
export function moveOut(move: StageMove, link: Link): void {
	if (move.kind === "solo") openPlane(move.home);
	else if (move.kind === "plane") closeItem(move.desk, move.item);
	else closePane(move.desk, move.item, link.plane);
	set(addTray(current, link));
}

/**
 * Tray `link`: add it to the stack and open its window. A plane the stage shows
 * leaves the stage first, so it opens unlocked; the solo home plane has nowhere
 * to leave to and stays.
 */
export function trayPlane(link: Link): void {
	if (!link.plane) return;
	const move = stageTrayMove(currentRoute(), link.plane, homePlane());
	if (move.kind === "stay") return;
	if (move.kind === "tray") set(addTray(current, link));
	else moveOut(move, link);
}

/**
 * Tray `link` again, as a pane of its own: "Open again in tray". The plane
 * stays wherever it shows already (the stage, another tray), and this tray
 * runs it apart, under a minted tray id (./model.ts `addTrayAgain`).
 */
export function trayAgain(link: Link): void {
	if (!link.plane) return;
	set(addTrayAgain(current, link, mintTrayId(current, link.plane)));
}

/** Close the tray `id` (its pane's id), quietly: a close, an expand, a plane gone. */
export function closeTrayPane(id: string): void {
	set(removeTray(current, id));
}

/** The link the tray `id` shows: its plane with its params. */
export function trayLink(id: string): Link {
	return { plane: planeOfTray(current, id), params: current.params[id] ?? {} };
}

/** Move the tray `id` onto the stage, solo: "Open full", on desktop and phone. */
export function trayToFull(id: string): void {
	const link = trayLink(id);
	closeTrayPane(id);
	openPlane(link);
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

/** The trays as a layer draws them, and the planes the stage shows, which lock theirs. */
export type LockedTrays = { trays: TrayState; locked: ReadonlySet<string> };

/**
 * Keep the open-on-stage rule while mounted: a plane the stage shows (a
 * navigation, an open, a drop, back) shuts its tray, which stays in the bar
 * locked. Returns the trays already shut, so the render before the store
 * catches up never mounts a plane's pane twice. Each shell's tray layer
 * runs it.
 */
export function useLockedTrays(): LockedTrays {
	const trays = useTrays();
	const routes = useRoutes();
	const routesKey = routes.join("\n");
	// On the trays too: one opened while the stage still showed it shuts as well.
	// biome-ignore lint/correctness/useExhaustiveDependencies: the routes are compared by their key.
	useEffect(() => set(shutShown(current, routes)), [routesKey, trays]);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the routes are compared by their key.
	return useMemo(
		() => ({ trays: shutShown(trays, routes), locked: new Set(routes) }),
		[trays, routesKey],
	);
}

/**
 * The trays whose tray pane is open, with their planes and params: the ones
 * that show a pane, for the shown-planes report (../core/shown.ts).
 */
export function useOpenTrays(): TrayPlane[] {
	const { trays, locked } = useLockedTrays();
	return openTrayPlanes(trays, locked, touchDevice).map((pane) => ({
		pane,
		plane: planeOfTray(trays, pane),
		params: trays.params[pane] ?? {},
	}));
}

/**
 * Whether `plane` shows already: the stage shows it, or a tray holds it (open
 * or shut). What offers "Open again in tray" (../menu/PlaneMenuItems.tsx).
 */
export function useShownAnywhere(plane: string): boolean {
	const trays = useTrays();
	const routes = useRoutes();
	return routes.includes(plane) || trays.order.some((id) => planeOfTray(trays, id) === plane);
}

/**
 * Drop the trays of planes the space no longer has, each time its tree
 * lands: one restored on load may name a plane deleted since, and a shut
 * tray shows no pane to notice a delete. Only on a tree change, never on a
 * tray's: a plane made a moment ago may tray before its row lands.
 */
export function useDropMissingTrays(sidebar: Path | null): void {
	const tree = usePlaneTree(sidebar);
	const loaded = usePlaneTreeLoaded(sidebar);
	useEffect(() => {
		if (loaded) set(withoutMissing(current, (id) => id in tree));
	}, [loaded, tree]);
}
