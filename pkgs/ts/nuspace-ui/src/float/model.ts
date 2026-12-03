// The floats' decisions, as plain functions. No React, no storage.
//
// Floats are planes opened in floating windows over the main surface. Their
// state is the kit stack's (the mode, the bar's order, which windows are
// open, the side panel's float, the phone's front and mini player, sizes,
// places, the panel's width) plus the params each floated plane is shown
// with. The float id is the plane id.
//
// A float is a regular pane only while its window is open (`openFloatPlanes`):
// a shut one is a chip in the bar, shows no pane and is not reported as
// shown. On a desktop the open ones are the windows the kit draws open (in
// side, the panel's); on the phone, the sheet's front float, minimized or
// not: the mini player keeps it running.
//
// One plane is never in main and in a float at once. A plane main starts
// showing shuts its float, which stays in the bar, locked (`shutShown`):
// nothing closes it, and once main stops showing the plane it unlocks, still
// shut. Opening a float the other way round moves the plane out of main
// first (`mainFloatMove`), so it opens unlocked.
//
// The stored state is read back through `parseFloats`, which keeps what is
// sound and drops the rest: a bad id, a duplicate, a bad mode, size or place,
// params that are not strings, anything past the cap. Planes the space no
// longer has drop once its tree is known (`withoutMissing`).
//
// Every function returns the same object when nothing changes, so the store
// (./store.ts) skips the write and the render on identity.

import {
	closeFloat,
	FLOAT_MAX,
	type FloatMode,
	type FloatPoint,
	type FloatSize,
	type FloatStackState,
	floatStackState,
	openFloat,
	setFloatOpen,
	shownFront,
	shownWindows,
	trimFloats,
} from "@nustackdev/ui-kit";
import { type Link, type Params, type Route, shapeOf } from "../core/router";
import type { FloatedPlane } from "../core/shown";
import * as M from "../desk/model";

/** The kit stack's state plus the params each floated plane is shown with. */
export type FloatState = FloatStackState & {
	/** Params per floated plane; every plane in `order` has an entry. */
	params: Readonly<Record<string, Params>>;
};

/** What a locked float's item says: main shows its plane. */
export const OPEN_IN_MAIN = "Open in main";

/** Nothing floats. */
export const NO_FLOATS: FloatState = { ...floatStackState(), params: {} };

/** The floated planes with their params, in bar order. */
export function floatedPlanes(state: FloatState): FloatedPlane[] {
	return state.order.map((plane) => ({ plane, params: state.params[plane] ?? {} }));
}

/** `params` cut to the planes in `order`; the same object when nothing goes. */
function paramsFor(
	params: Readonly<Record<string, Params>>,
	order: readonly string[],
): Readonly<Record<string, Params>> {
	const keys = Object.keys(params);
	if (keys.length === order.length && order.every((id) => id in params)) return params;
	return Object.fromEntries(order.map((id) => [id, params[id] ?? {}]));
}

/** `stack` with `state`'s params, cut to its order; `state` itself when nothing changed. */
function withParams(state: FloatState, stack: FloatStackState): FloatState {
	const params = paramsFor(state.params, stack.order);
	if (sameStack(stack, state) && params === state.params) return state;
	return { ...stack, params };
}

/**
 * Float `link`: add it to the stack and open its window in front, shown with
 * the link's params. Past `max` the kit's cap evicts a float, and its params
 * go with it.
 */
export function addFloat(state: FloatState, link: Link, max: number = FLOAT_MAX): FloatState {
	const { state: stack } = openFloat(state, link.plane, max);
	const was = state.params[link.plane];
	const same = was !== undefined && M.sameLink({ plane: link.plane, params: was }, link);
	const params = paramsFor(
		same ? state.params : { ...state.params, [link.plane]: { ...link.params } },
		stack.order,
	);
	if (stack === state && params === state.params) return state;
	return { ...stack, params };
}

/** Close the float of plane `id`. Not floating: the same state. */
export function removeFloat(state: FloatState, id: string): FloatState {
	const stack = closeFloat(state, id);
	return stack === state ? state : withParams(state, stack);
}

function sameList(a: readonly string[], b: readonly string[]): boolean {
	return a.length === b.length && a.every((x, i) => x === b[i]);
}

/** Whether two stack states hold the same thing, field by field. */
function sameStack(a: FloatStackState, b: FloatStackState): boolean {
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
 * move, close). The params follow the order: a float the stack closed loses
 * its params. The stack never adds a float, so one the store does not know
 * is dropped.
 */
export function withStack(state: FloatState, stack: FloatStackState): FloatState {
	const order = stack.order.filter((id) => id in state.params);
	const repaired = floatStackState({ ...stack, order });
	return withParams(state, repaired);
}

/**
 * The floats with the planes main shows (`routes`) shut: those are open in
 * main. They stay in the bar, locked while main shows them.
 */
export function shutShown(state: FloatState, routes: readonly string[]): FloatState {
	let stack: FloatStackState = state;
	for (const id of routes) stack = setFloatOpen(stack, id, false);
	return stack === state ? state : withParams(state, stack);
}

/** The floats without the planes `known` says the space no longer has. */
export function withoutMissing(state: FloatState, known: (plane: string) => boolean): FloatState {
	let next = state;
	for (const id of state.order) if (!known(id)) next = removeFloat(next, id);
	return next;
}

/**
 * The floats whose window is open, the ones that show a pane: on a desktop
 * the windows the kit draws open (in side, the panel's), on the phone
 * (`touch`) the sheet's front float. A float main shows (`locked`) is never
 * one of them.
 */
export function openFloatPlanes(
	state: FloatStackState,
	locked: ReadonlySet<string>,
	touch: boolean,
): string[] {
	const live = new Set(state.order.filter((id) => !locked.has(id)));
	if (!touch) return shownWindows(state, live);
	const front = shownFront(state, live);
	return front === null ? [] : [front];
}

// -- Moving out of main -------------------------------------------------------

/** How a plane main shows leaves it for a float. */
export type MainMove =
	/** A solo plane: main goes home. */
	| { kind: "solo"; home: string }
	/** A plane item: out of its desk. */
	| { kind: "plane"; desk: string; item: string }
	/** A pane in a strip: out of the strip. */
	| { kind: "strip"; desk: string; item: string };

/** What floating `plane` does first, given what main shows. */
export type FloatMove =
	/** Main shows nothing of it: it floats as it is. */
	| { kind: "float" }
	/** Main shows it and it cannot leave (the solo home plane): nothing floats. */
	| { kind: "stay" }
	| MainMove;

/**
 * What floating `plane` does first, given the route main shows and the home
 * plane (`home`, "" while the roles are unknown).
 */
export function mainFloatMove(route: Route, plane: string, home: string): FloatMove {
	if (route.kind === "solo") {
		if (route.plane !== plane) return { kind: "float" };
		return home && home !== plane ? { kind: "solo", home } : { kind: "stay" };
	}
	if (route.kind !== "item") return { kind: "float" };
	const { desk, item } = route;
	if (item.kind === "plane") {
		return M.shown(item).plane === plane
			? { kind: "plane", desk, item: item.id }
			: { kind: "float" };
	}
	return M.locate(item, plane) ? { kind: "strip", desk, item: item.id } : { kind: "float" };
}

// -- Reading the stored state ------------------------------------------------

const MODES: readonly FloatMode[] = ["bottom", "side", "free"];

function isRecord(x: unknown): x is Record<string, unknown> {
	return typeof x === "object" && x !== null && !Array.isArray(x);
}

function isPlaneId(x: unknown): x is string {
	return (
		typeof x === "string" && x !== "" && shapeOf(`/p/${encodeURIComponent(x)}`).kind === "plane"
	);
}

const positive = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v) && v > 0;
const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

function sizeOf(x: unknown): FloatSize | null {
	if (!isRecord(x)) return null;
	const { width, height } = x;
	return positive(width) && positive(height) ? { width, height } : null;
}

function pointOf(x: unknown): FloatPoint | null {
	if (!isRecord(x)) return null;
	const { x: left, y: top } = x;
	return finite(left) && finite(top) ? { x: left, y: top } : null;
}

/** The sound entries of a stored record, for the planes in `order` only. */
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
 * The floats a stored string holds, repaired: what is sound stays, the rest
 * drops, never a throw. Nothing stored, or nothing readable, is no floats.
 */
export function parseFloats(raw: string | null, max: number = FLOAT_MAX): FloatState {
	if (raw === null) return NO_FLOATS;
	let data: unknown;
	try {
		data = JSON.parse(raw);
	} catch {
		return NO_FLOATS;
	}
	if (!isRecord(data)) return NO_FLOATS;
	const order: string[] = [];
	if (Array.isArray(data.order)) {
		for (const id of data.order) if (isPlaneId(id) && !order.includes(id)) order.push(id);
	}
	const stack = floatStackState({
		mode: MODES.includes(data.mode as FloatMode) ? (data.mode as FloatMode) : "bottom",
		order,
		open: idsOf(data.open),
		side: typeof data.side === "string" ? data.side : null,
		front: typeof data.front === "string" ? data.front : null,
		minimized: data.minimized === true,
		sizes: byPlane(data.sizes, order, sizeOf),
		positions: byPlane(data.positions, order, pointOf),
		sideWidth: positive(data.sideWidth) ? data.sideWidth : null,
	});
	const { state: fit } = trimFloats(stack, max);
	const stored = isRecord(data.params) ? data.params : {};
	const params = Object.fromEntries(fit.order.map((id) => [id, paramsOf(stored[id])]));
	return { ...fit, params };
}

/** The string `parseFloats` reads back: the whole stack state and the params. */
export function serializeFloats(state: FloatState): string {
	const { mode, order, open, side, front, minimized, sizes, positions, sideWidth, params } = state;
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
	});
}
