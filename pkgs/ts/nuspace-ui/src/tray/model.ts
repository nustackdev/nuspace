// The trays' decisions, as plain functions. No React, no storage.
//
// Trays are planes opened in tray panes over the stage. Their
// state is the kit stack's (the mode, the bar's order, which tray panes are
// open, the side panel's tray, the phone's front and mini player, sizes,
// places, the panel's width) plus the params each tray is shown with.
//
// A tray's id is its pane's id (../pane/id.ts). A plane's first tray is
// keyed by the plane's own id, the pane the stage shows it in, so a plane
// moving between the stage and its tray keeps its pane and its run. A plane
// opened again while already shown (`addTrayAgain`) gets a tray of its own
// under a minted id, kept in `planes`: a second pane on the same plane, with
// its own run. `planeOfTray` reads either.
//
// A tray is a regular pane only while its tray pane is open (`openTrayPlanes`):
// a shut one is a chip in the bar, shows no pane and is not reported as
// shown. On a desktop the open ones are the tray panes the kit draws open (in
// side, the panel's); on the phone, the sheet's front tray, minimized or
// not: the mini player keeps it running.
//
// One pane is never on the stage and in a tray at once. A plane the stage starts
// showing shuts its first tray, which stays in the bar, locked (`shutShown`):
// nothing closes it, and once the stage stops showing the plane it unlocks, still
// shut. Opening a tray the other way round moves the plane off the stage
// first (`stageTrayMove`), so it opens unlocked. A tray opened again is
// another pane, so the stage never locks it.
//
// The stored state is read back through `parseTrays`, which keeps what is
// sound and drops the rest: a bad id, a duplicate, a bad mode, size or place,
// params that are not strings, anything past the cap. Planes the space no
// longer has drop once its tree is known (`withoutMissing`).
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
	type TrayMode,
	type TrayPoint,
	type TraySize,
	type TrayStackState,
	trayStackState,
	trimTrays,
} from "@nustackdev/ui-kit";
import { hrefFor, type Link, type Params, type Route, shapeOf } from "../core/router";
import type { TrayPlane } from "../core/shown";
import * as M from "../desk/model";

/** The kit stack's state plus the params each tray is shown with, and the plane of each tray opened again. */
export type TrayState = TrayStackState & {
	/** Params per tray; every tray in `order` has an entry. */
	params: Readonly<Record<string, Params>>;
	/**
	 * The plane of each tray whose id is not its plane's: one opened again
	 * (`addTrayAgain`). A tray left out is keyed by its plane.
	 */
	planes: Readonly<Record<string, string>>;
};

/** The tray bar's accessible name (the kit's own default says "Floating windows"). */
export const TRAY_LABEL = "Tray";

/** What a locked tray's item says: the stage shows its plane. */
export const OPEN_ON_STAGE = "Open on stage";

/** The menu item that opens a plane in a tray of its own, wherever it shows already. */
export const OPEN_AGAIN_IN_TRAY = "Open again in tray";

/** Nothing trays. */
export const NO_TRAYS: TrayState = { ...trayStackState(), params: {}, planes: {} };

/** The plane the tray `id` shows. */
export function planeOfTray(state: Pick<TrayState, "planes">, id: string): string {
	return state.planes[id] ?? id;
}

/** The trays with their planes and params, in bar order. */
export function trayPlanes(state: TrayState): TrayPlane[] {
	return state.order.map((pane) => ({
		pane,
		plane: planeOfTray(state, pane),
		params: state.params[pane] ?? {},
	}));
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

/** `planes` cut to the trays in `order`; the same object when nothing goes. */
function planesFor(
	planes: Readonly<Record<string, string>>,
	order: readonly string[],
): Readonly<Record<string, string>> {
	const keys = Object.keys(planes);
	if (keys.every((id) => order.includes(id))) return planes;
	return Object.fromEntries(keys.filter((id) => order.includes(id)).map((id) => [id, planes[id]]));
}

/** `stack` with `state`'s params and planes, cut to its order; `state` itself when nothing changed. */
function withParams(state: TrayState, stack: TrayStackState): TrayState {
	const params = paramsFor(state.params, stack.order);
	const planes = planesFor(state.planes, stack.order);
	if (sameStack(stack, state) && params === state.params && planes === state.planes) return state;
	return { ...stack, params, planes };
}

/**
 * Tray `link`: add it to the stack and open its tray pane in front, shown with
 * the link's params. Past `max` the kit's cap evicts a tray, and its params
 * go with it.
 */
export function addTray(state: TrayState, link: Link, max: number = TRAY_MAX): TrayState {
	return openAs(state, link.plane, link, max);
}

/** Open the tray `id` showing `link`, in front; see `addTray`. */
function openAs(state: TrayState, id: string, link: Link, max: number): TrayState {
	const { state: stack } = openTray(state, id, max);
	const was = state.params[id];
	const same = was !== undefined && M.sameLink({ plane: link.plane, params: was }, link);
	const params = paramsFor(
		same ? state.params : { ...state.params, [id]: { ...link.params } },
		stack.order,
	);
	const named = id === link.plane || state.planes[id] === link.plane;
	const planes = planesFor(
		named ? state.planes : { ...state.planes, [id]: link.plane },
		stack.order,
	);
	if (stack === state && params === state.params && planes === state.planes) return state;
	return { ...stack, params, planes };
}

/**
 * Tray `link` again, as a pane of its own under the tray id `id`: the plane
 * may show on the stage or in another tray already, and stays there. Opened
 * in front, like `addTray`; the cap applies the same way.
 */
export function addTrayAgain(
	state: TrayState,
	link: Link,
	id: string,
	max: number = TRAY_MAX,
): TrayState {
	if (!link.plane || !id || id === link.plane) return addTray(state, link, max);
	return openAs(state, id, link, max);
}

/** A tray id for `plane` opened again: its id and a short tail, unique in `state`. */
export function mintTrayId(
	state: TrayState,
	plane: string,
	random: () => number = Math.random,
): string {
	for (;;) {
		const id = `${plane}_${Math.floor(random() * 36 ** 4)
			.toString(36)
			.padStart(4, "0")}`;
		if (!state.order.includes(id) && id !== plane) return id;
	}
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
		a.sideWidth === b.sideWidth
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
 * the stage, in the same pane (the plane's first tray). They stay in the bar,
 * locked while the stage shows them. A tray opened again is its own pane: it
 * stays as it is.
 */
export function shutShown(state: TrayState, routes: readonly string[]): TrayState {
	let stack: TrayStackState = state;
	for (const id of routes) stack = setTrayOpen(stack, id, false);
	return stack === state ? state : withParams(state, stack);
}

/** The trays without the planes `known` says the space no longer has. */
export function withoutMissing(state: TrayState, known: (plane: string) => boolean): TrayState {
	let next = state;
	for (const id of state.order) if (!known(planeOfTray(state, id))) next = removeTray(next, id);
	return next;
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

function pointOf(x: unknown): TrayPoint | null {
	if (!isRecord(x)) return null;
	const { x: left, y: top } = x;
	return finite(left) && finite(top) ? { x: left, y: top } : null;
}

/** The sound entries of a stored record, for the trays in `order` only. */
function byPlane<T>(
	x: unknown,
	order: readonly string[],
	read: (v: unknown) => T | null,
): Record<string, T> {
	const out: Record<string, T> = {};
	if (!isRecord(x)) return out;
	for (const id of order) {
		const v = read(x[id]);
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
	const storedPlanes = isRecord(data.planes) ? data.planes : {};
	const order: string[] = [];
	const planes: Record<string, string> = {};
	if (Array.isArray(data.order)) {
		for (const id of data.order) {
			if (!isPlaneId(id) || order.includes(id)) continue;
			const plane = storedPlanes[id];
			if (plane !== undefined && (!isPlaneId(plane) || plane === id)) continue;
			order.push(id);
			if (plane !== undefined) planes[id] = plane;
		}
	}
	const stack = trayStackState({
		mode: MODES.includes(data.mode as TrayMode) ? (data.mode as TrayMode) : "bottom",
		order,
		open: idsOf(data.open),
		side: typeof data.side === "string" ? data.side : null,
		front: typeof data.front === "string" ? data.front : null,
		minimized: data.minimized === true,
		sizes: byPlane(data.sizes, order, sizeOf),
		positions: byPlane(data.positions, order, pointOf),
		sideWidth: positive(data.sideWidth) ? data.sideWidth : null,
	});
	const { state: fit } = trimTrays(stack, max);
	const stored = isRecord(data.params) ? data.params : {};
	const params = Object.fromEntries(fit.order.map((id) => [id, paramsOf(stored[id])]));
	return { ...fit, params, planes: planesFor(planes, fit.order) };
}

/** The string `parseTrays` reads back: the whole stack state and the params. */
export function serializeTrays(state: TrayState): string {
	const { mode, order, open, side, front, minimized, sizes, positions, sideWidth, params, planes } =
		state;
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
		params,
		planes,
	});
}
