// The floats of this device: the one store the float layers, the open actions
// and the shown-planes report read.
//
// Per device, not per desk and not on the server: the whole stack state (the
// mode included) and the params per plane live in localStorage, read once at
// load and written on every change. No sync between browser tabs; the last
// tab to change it writes what the next load reads. Storage that throws
// (private mode, disabled) leaves the floats for the session only.
//
// The decisions are ./model.ts, pure. This module only holds the current
// state, writes it and tells subscribers, the way ../core/theme.ts does, and
// runs the two rules that follow main and the space: a plane main shows shuts
// its float, locked (`useLockedFloats`), and a plane the space no longer has
// leaves the floats (`useDropMissingFloats`).

import type { Path } from "@nustackdev/ui-core";
import { type FloatStackState, touchDevice } from "@nustackdev/ui-kit";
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
import type { FloatedPlane } from "../core/shown";
import { usePlaneTree, usePlaneTreeLoaded } from "../sidebar/state";
import {
	addFloat,
	type FloatState,
	type MainMove,
	mainFloatMove,
	openFloatPlanes,
	parseFloats,
	removeFloat,
	serializeFloats,
	shutShown,
	withoutMissing,
	withStack,
} from "./model";

const KEY = "nuspace.float";

const subscribers = new Set<() => void>();

function stored(): string | null {
	try {
		return window.localStorage.getItem(KEY);
	} catch {
		return null;
	}
}

let current: FloatState = parseFloats(stored());

function set(next: FloatState): void {
	if (next === current) return;
	current = next;
	try {
		window.localStorage.setItem(KEY, serializeFloats(next));
	} catch {
		// Not persisted; the session still has it.
	}
	for (const cb of subscribers) cb();
}

/** The floats now. Callable outside a render. */
export function getFloats(): FloatState {
	return current;
}

/** The home plane, "" while the roles are unknown. */
function homePlane(): string {
	return planeLinkOf("/")?.plane ?? "";
}

/** Float `link` after taking its plane out of main by `move`: it opens unlocked. */
export function moveOut(move: MainMove, link: Link): void {
	if (move.kind === "solo") openPlane(move.home);
	else if (move.kind === "plane") closeItem(move.desk, move.item);
	else closePane(move.desk, move.item, link.plane);
	set(addFloat(current, link));
}

/**
 * Float `link`: add it to the stack and open its window. A plane main shows
 * leaves main first, so it opens unlocked; the solo home plane has nowhere
 * to leave to and stays.
 */
export function floatPlane(link: Link): void {
	if (!link.plane) return;
	const move = mainFloatMove(currentRoute(), link.plane, homePlane());
	if (move.kind === "stay") return;
	if (move.kind === "float") set(addFloat(current, link));
	else moveOut(move, link);
}

/** Close the float of plane `id`, quietly: a close, an expand, a plane gone. */
export function closeFloatPlane(id: string): void {
	set(removeFloat(current, id));
}

/** The link the float of `plane` shows: the plane with its float's params. */
export function floatLink(plane: string): Link {
	return { plane, params: current.params[plane] ?? {} };
}

/** Move the float of `plane` into main, solo: "Open full", on desktop and phone. */
export function floatToFull(plane: string): void {
	const link = floatLink(plane);
	closeFloatPlane(plane);
	openPlane(link);
}

/** Take the kit stack's change (its `onStateChange`). */
export function setFloatState(next: FloatStackState): void {
	set(withStack(current, next));
}

function subscribe(cb: () => void): () => void {
	subscribers.add(cb);
	return () => subscribers.delete(cb);
}

/** The floats, re-rendering on every change. */
export function useFloats(): FloatState {
	return useSyncExternalStore(subscribe, getFloats, getFloats);
}

/** The floats as a layer draws them, and the planes main shows, which lock theirs. */
export type LockedFloats = { floats: FloatState; locked: ReadonlySet<string> };

/**
 * Keep the open-in-main rule while mounted: a plane main shows (a
 * navigation, an open, a drop, back) shuts its float, which stays in the bar
 * locked. Returns the floats already shut, so the render before the store
 * catches up never mounts a plane's pane twice. Each shell's float layer
 * runs it.
 */
export function useLockedFloats(): LockedFloats {
	const floats = useFloats();
	const routes = useRoutes();
	const routesKey = routes.join("\n");
	// On the floats too: one opened while main still showed it shuts as well.
	// biome-ignore lint/correctness/useExhaustiveDependencies: the routes are compared by their key.
	useEffect(() => set(shutShown(current, routes)), [routesKey, floats]);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the routes are compared by their key.
	return useMemo(
		() => ({ floats: shutShown(floats, routes), locked: new Set(routes) }),
		[floats, routesKey],
	);
}

/**
 * The floated planes whose window is open, with their params: the ones that
 * show a pane, for the shown-planes report (../core/shown.ts).
 */
export function useOpenFloats(): FloatedPlane[] {
	const { floats, locked } = useLockedFloats();
	return openFloatPlanes(floats, locked, touchDevice).map((plane) => ({
		plane,
		params: floats.params[plane] ?? {},
	}));
}

/**
 * Drop the floats of planes the space no longer has, each time its tree
 * lands: one restored on load may name a plane deleted since, and a shut
 * float shows no pane to notice a delete. Only on a tree change, never on a
 * float's: a plane made a moment ago may float before its row lands.
 */
export function useDropMissingFloats(sidebar: Path | null): void {
	const tree = usePlaneTree(sidebar);
	const loaded = usePlaneTreeLoaded(sidebar);
	useEffect(() => {
		if (loaded) set(withoutMissing(current, (id) => id in tree));
	}, [loaded, tree]);
}
