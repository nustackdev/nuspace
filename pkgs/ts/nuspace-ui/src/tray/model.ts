// The trays' decisions, as plain functions. No React, no storage.
//
// Trays are planes opened in tray panes over the stage. Their
// state is the kit stack's (the mode, the bar's order, which tray panes are
// open, the side panel's tray, the phone's front and mini player, sizes,
// places, the panel's width, the bottom strip's height) plus the params each
// tray is shown with.
//
// The tray holds each plane at most once, keyed by the plane's id, which is
// also its pane's id (../pane/id.ts): the pane the stage shows it in, so a
// plane moving between the stage and its tray keeps its pane and its run.
// Trying a plane already in the tray opens that tray, never a second one.
//
// A tray is a regular pane only while its tray pane is open (`openTrayPlanes`):
// a shut one is a chip in the bar, shows no pane and is not reported as
// shown. On a desktop the open ones are the tray panes the kit draws open (in
// side, the panel's); on the phone, the sheet's front tray, minimized or
// not: the mini player keeps it running.
//
// One pane is never on the stage and in a tray at once. A plane the stage starts
// showing shuts its tray, which stays in the bar, locked (`shutShown`):
// nothing closes it, and once the stage stops showing the plane it unlocks, still
// shut. Opening a tray the other way round moves the plane off the stage
// first (`stageTrayMove`), so it opens unlocked.
//
// The stored state is read back through `parseTrays`, which keeps what is
// sound and drops the rest: a bad id, a plane listed twice (the first
// stays), a bad mode, size or place, params that are not strings, anything
// past the cap. Planes the space no longer has drop once its tree shows them
// gone (`withoutMissing`, `goneFromTree`): never for a plane only out of the
// lazy tree, under a folded branch.
//
// Every function returns the same object when nothing changes, so the store
// (./store.ts) skips the write and the render on identity.

import {
	closeTray,
	openTray,
	setTrayOpen,
	shownFront,
	shownWindows,
	TRAY_MAX,
	type TrayCorner,
	type TrayMode,
	type TrayPlace,
	type TraySize,
	type TrayStackState,
	trayStackState,
	trimTrays,
} from "@nustackdev/ui-kit";
import { hrefFor, type Link, type Params, type Route, shapeOf } from "../core/router";
import type { TrayPlane } from "../core/shown";
import * as M from "../desk/model";
import type { PlaneTree } from "../sidebar/types";

/** The kit stack's state, keyed by plane, plus the params each tray is shown with. */
export type TrayState = TrayStackState & {
	/** Params per tray; every tray in `order` has an entry. */
	params: Readonly<Record<string, Params>>;
};

/** The tray bar's accessible name (the kit's own default says "Floating windows"). */
export const TRAY_LABEL = "Tray";

/** What a locked tray's item says: the stage shows its plane. */
export const OPEN_ON_STAGE = "Open on stage";

/** Nothing trays. */
export const NO_TRAYS: TrayState = { ...trayStackState(), params: {} };

/** The trays with their planes and params, in bar order: each tray's pane is its plane's. */
export function trayPlanes(state: TrayState): TrayPlane[] {
	return state.order.map((plane) => ({ pane: plane, plane, params: state.params[plane] ?? {} }));
}

/** `params` cut to the trays in `order`; the same object when nothing goes. */
function paramsFor(
	params: Readonly<Record<string, Params>>,
	order: readonly string[],
): Readonly<Record<string, Params>> {
	const keys = Object.keys(params);
	if (keys.length === order.length && order.every((id) => id in params)) return params;
	return Object.fromEntries(order.map((id) => [id, params[id] ?? {}]));
}

/** `stack` with `state`'s params, cut to its order; `state` itself when nothing changed. */
function withParams(state: TrayState, stack: TrayStackState): TrayState {
	const params = paramsFor(state.params, stack.order);
	if (sameStack(stack, state) && params === state.params) return state;
	return { ...stack, params };
}

/**
 * Tray `link`: add its plane to the stack and open its tray pane in front,
 * shown with the link's params. A plane the tray holds already is not added
 * again: its one tray opens, in front, with the link's params. Past `max` the
 * kit's cap evicts a tray, and its params go with it.
 */
export function addTray(state: TrayState, link: Link, max: number = TRAY_MAX): TrayState {
	const id = link.plane;
	const { state: stack } = openTray(state, id, max);
	const was = state.params[id];
	const same = was !== undefined && M.sameLink({ plane: id, params: was }, link);
	const params = paramsFor(
		same ? state.params : { ...state.params, [id]: { ...link.params } },
		stack.order,
	);
	if (stack === state && params === state.params) return state;
	return { ...stack, params };
}

/** Close the tray `id`. Not in the tray: the same state. */
export function removeTray(state: TrayState, id: string): TrayState {
	const stack = closeTray(state, id);
	return stack === state ? state : withParams(state, stack);
}

function sameList(a: readonly string[], b: readonly string[]): boolean {
	return a.length === b.length && a.every((x, i) => x === b[i]);
}

/** Whether two stack states hold the same thing, field by field. */
function sameStack(a: TrayStackState, b: TrayStackState): boolean {
	return (
		a.mode === b.mode &&
		sameList(a.order, b.order) &&
		sameList(a.open, b.open) &&
		a.side === b.side &&
		a.front === b.front &&
		a.minimized === b.minimized &&
		a.sizes === b.sizes &&
		a.positions === b.positions &&
		a.sideWidth === b.sideWidth &&
		a.bottomHeight === b.bottomHeight
	);
}

/**
 * The stack after the kit reports a change (open, shut, raise, mode, resize,
 * move, close). The params and planes follow the order: a tray the stack
 * closed loses them. The stack never adds a tray, so one the store does not
 * know is dropped.
 */
export function withStack(state: TrayState, stack: TrayStackState): TrayState {
	const order = stack.order.filter((id) => id in state.params);
	const repaired = trayStackState({ ...stack, order });
	return withParams(state, repaired);
}

/**
 * The trays with the planes the stage shows (`routes`) shut: those are open on
 * the stage, in the same pane. They stay in the bar, locked while the stage
 * shows them.
 */
export function shutShown(state: TrayState, routes: readonly string[]): TrayState {
	let stack: TrayStackState = state;
	for (const id of routes) stack = setTrayOpen(stack, id, false);
	return stack === state ? state : withParams(state, stack);
}

/** The trays without the planes `known` says the space no longer has. */
export function withoutMissing(state: TrayState, known: (plane: string) => boolean): TrayState {
	let next = state;
	for (const id of state.order) if (!known(id)) next = removeTray(next, id);
	return next;
}

/**
 * Whether the space's tree shows `plane` gone, given the branch it was last
 * seen in (`parent`, undefined for never seen). The tree is lazy: a row ships
 * only under a branch the tab has open, so a plane under a folded branch (a
 * parent folded, a fresh tab, a reload) is out of it too. Gone only when the
 * branch it sat in still ships open, listing planes and not it; root's
 * branch is always open. Anything else is not known gone: an open tray's pane
 * says so itself (../pane/Pane.tsx).
 */
export function goneFromTree(tree: PlaneTree, plane: string, parent: string | undefined): boolean {
	if (plane in tree || parent === undefined) return false;
	const row = tree[parent];
	if (!row) return false;
	const open = row.parent === row.id || row.children.length > 0;
	return open && !row.children.includes(plane);
}

/**
 * The trays whose tray pane is open, the ones that show a pane: on a desktop
 * the tray panes the kit draws open (in side, the panel's), on the phone
 * (`touch`) the sheet's front tray. A tray the stage shows (`locked`) is never
 * one of them.
 */
export function openTrayPlanes(
	state: TrayStackState,
	locked: ReadonlySet<string>,
	touch: boolean,
): string[] {
	const live = new Set(state.order.filter((id) => !locked.has(id)));
	if (!touch) return shownWindows(state, live);
	const front = shownFront(state, live);
	return front === null ? [] : [front];
}

// -- Moving off the stage -------------------------------------------------------

/** How a plane the stage shows leaves it for a tray. */
export type StageMove =
	/** A solo plane: the stage goes home. */
	| { kind: "solo"; home: string }
	/** A plane item: out of its desk. */
	| { kind: "plane"; desk: string; item: string }
	/** A pane in a strip: out of the strip. */
	| { kind: "strip"; desk: string; item: string };

/** What putting `plane` in the tray does first, given what the stage shows. */
export type TrayMove =
	/** The stage shows nothing of it: it goes in the tray as it is. */
	| { kind: "tray" }
	/** The stage shows it and it cannot leave (the solo home plane): nothing moves. */
	| { kind: "stay" }
	| StageMove;

/**
 * What putting `plane` in the tray does first, given the route the stage shows and the home
 * plane (`home`, "" while the roles are unknown).
 */
export function stageTrayMove(route: Route, plane: string, home: string): TrayMove {
	if (route.kind === "solo") {
		if (route.plane !== plane) return { kind: "tray" };
		return home && home !== plane ? { kind: "solo", home } : { kind: "stay" };
	}
	if (route.kind !== "item") return { kind: "tray" };
	const { desk, item } = route;
	if (item.kind === "plane") {
		return M.shown(item).plane === plane
			? { kind: "plane", desk, item: item.id }
			: { kind: "tray" };
	}
	return M.locate(item, plane) ? { kind: "strip", desk, item: item.id } : { kind: "tray" };
}

// -- Reading the stored state ------------------------------------------------

const MODES: readonly TrayMode[] = ["bottom", "side", "free"];

function isRecord(x: unknown): x is Record<string, unknown> {
	return typeof x === "object" && x !== null && !Array.isArray(x);
}

function isPlaneId(x: unknown): x is string {
	return typeof x === "string" && x !== "" && shapeOf(hrefFor(x)).kind === "plane";
}

const positive = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v) && v > 0;
const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

function sizeOf(x: unknown): TraySize | null {
	if (!isRecord(x)) return null;
	const { width, height } = x;
	return positive(width) && positive(height) ? { width, height } : null;
}

const CORNERS: readonly TrayCorner[] = ["top-left", "top-right", "bottom-left", "bottom-right"];

/**
 * A free pane's stored place: off a corner of the window, or (stored before
 * places were pinned) a top left on the stage, which the kit reads as such.
 */
function placeOf(x: unknown): TrayPlace | null {
	if (!isRecord(x)) return null;
	const { x: left, y: top, corner } = x;
	if (!finite(left) || !finite(top)) return null;
	return CORNERS.includes(corner as TrayCorner)
		? { corner: corner as TrayCorner, x: left, y: top }
		: { x: left, y: top };
}

/** The sound entries of a stored record, for the trays in `order` only, each read under its stored id (`from`). */
function byPlane<T>(
	x: unknown,
	order: readonly string[],
	from: Readonly<Record<string, string>>,
	read: (v: unknown) => T | null,
): Record<string, T> {
	const out: Record<string, T> = {};
	if (!isRecord(x)) return out;
	for (const id of order) {
		const v = read(x[from[id]]);
		if (v !== null) out[id] = v;
	}
	return out;
}

function paramsOf(x: unknown): Params {
	if (!isRecord(x)) return {};
	const out: Params = {};
	for (const [k, v] of Object.entries(x)) if (typeof v === "string") out[k] = v;
	return out;
}

function idsOf(x: unknown): string[] {
	return Array.isArray(x) ? x.filter((id): id is string => typeof id === "string") : [];
}

/**
 * The trays a stored string holds, repaired: what is sound stays, the rest
 * drops, never a throw. Nothing stored, or nothing readable, is no trays.
 */
export function parseTrays(raw: string | null, max: number = TRAY_MAX): TrayState {
	if (raw === null) return NO_TRAYS;
	let data: unknown;
	try {
		data = JSON.parse(raw);
	} catch {
		return NO_TRAYS;
	}
	if (!isRecord(data)) return NO_TRAYS;
	// One tray per plane: a plane listed twice keeps its first place. A tray
	// stored under an id that is not its plane's (`planes`, written when a
	// plane could sit in the tray twice) reads as its plane's.
	const storedPlanes = isRecord(data.planes) ? data.planes : {};
	const order: string[] = [];
	const from: Record<string, string> = {};
	if (Array.isArray(data.order)) {
		for (const id of data.order) {
			if (!isPlaneId(id)) continue;
			const plane = storedPlanes[id] ?? id;
			if (!isPlaneId(plane) || order.includes(plane)) continue;
			order.push(plane);
			from[plane] = id;
		}
	}
	const planeOf = (id: string): string => {
		const plane = storedPlanes[id];
		return typeof plane === "string" && from[plane] === id ? plane : id;
	};
	const idOf = (x: unknown): string | null => (typeof x === "string" ? planeOf(x) : null);
	const stack = trayStackState({
		mode: MODES.includes(data.mode as TrayMode) ? (data.mode as TrayMode) : "bottom",
		order,
		open: idsOf(data.open).map(planeOf),
		side: idOf(data.side),
		front: idOf(data.front),
		minimized: data.minimized === true,
		sizes: byPlane(data.sizes, order, from, sizeOf),
		positions: byPlane(data.positions, order, from, placeOf),
		sideWidth: positive(data.sideWidth) ? data.sideWidth : null,
		bottomHeight: positive(data.bottomHeight) ? data.bottomHeight : null,
	});
	const { state: fit } = trimTrays(stack, max);
	const stored = isRecord(data.params) ? data.params : {};
	const params = Object.fromEntries(fit.order.map((id) => [id, paramsOf(stored[from[id]])]));
	return { ...fit, params };
}

/** The string `parseTrays` reads back: the whole stack state and the params. */
export function serializeTrays(state: TrayState): string {
	const {
		mode,
		order,
		open,
		side,
		front,
		minimized,
		sizes,
		positions,
		sideWidth,
		bottomHeight,
		params,
	} = state;
	return JSON.stringify({
		mode,
		order,
		open,
		side,
		front,
		minimized,
		sizes,
		positions,
		sideWidth,
		bottomHeight,
		params,
	});
}
