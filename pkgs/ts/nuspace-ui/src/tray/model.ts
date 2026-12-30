// The tray's decisions, as plain functions. No React, no storage.
//
// The tray holds Cells in small windows over the stage. Its state is that of
// softstone's stack (the mode, the bar's order, which windows are open, the side
// panel's one, sizes, places, the panel's width, the bottom strip's height),
// plus of each Cell the params it shows with and how it looked last. It holds
// a Cell once, by its id: opening one that it holds opens its one window.
//
// A window shows its Cell only while it is open. Minimized it is an item in
// the bar, which shows nothing, so its Cell is not in the open list.
//
// What is stored is read back through `parseTrays`, which keeps what is sound
// and drops the rest, never a throw.
//
// Every function returns the same object when nothing changes, so the store
// (./store.ts) skips the write and the render.

import {
	closeTray,
	openTray,
	type TrayCorner,
	type TrayMode,
	type TrayPlace,
	type TraySize,
	type TrayStackState,
	trayStackState,
	trimTrays,
} from "@softstone/ui";
import type { Link, Look, Params } from "../core/wire";

type ByCell<T> = Readonly<Record<string, T>>;

export type TrayState = TrayStackState & {
	/** Of every Cell in `order`. */
	params: ByCell<Params>;
	/** How a Cell looked last, for the bar: the lists have only those that show or are open. */
	looks: ByCell<Look>;
};

/** The most windows it holds. Past it softstone takes out one that is minimized, else the oldest. */
export const TRAY_CAP = 5;

/** Nothing in it. */
export const NO_TRAYS: TrayState = { ...trayStackState(), params: {}, looks: {} };

/** `all` cut to the Cells in `order`; the same object when nothing goes. */
function onlyOf<T>(all: ByCell<T>, order: readonly string[]): ByCell<T> {
	const kept = Object.entries(all).filter(([id]) => order.includes(id));
	return kept.length === Object.keys(all).length ? all : Object.fromEntries(kept);
}

const sameList = (a: readonly string[], b: readonly string[]) =>
	a.length === b.length && a.every((x, i) => x === b[i]);

function sameState(a: TrayState, b: TrayState): boolean {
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
		a.bottomHeight === b.bottomHeight &&
		a.params === b.params &&
		a.looks === b.looks
	);
}

/** `stack` with the params and looks of what it holds; `was` itself when that is no other. */
function whole(
	was: TrayState,
	stack: TrayStackState,
	params: ByCell<Params> = was.params,
): TrayState {
	const { order } = stack;
	const next = { ...stack, params: onlyOf(params, order), looks: onlyOf(was.looks, order) };
	return sameState(next, was) ? was : next;
}

function sameParams(a: Params | undefined, b: Params): boolean {
	const keys = Object.keys(b);
	return !!a && Object.keys(a).length === keys.length && keys.every((key) => a[key] === b[key]);
}

/** `state.params` with those of `link`; the same object when they are no others. */
function withLink(state: TrayState, { cell, params }: Link): ByCell<Params> {
	return sameParams(state.params[cell], params)
		? state.params
		: { ...state.params, [cell]: { ...params } };
}

/** Open the window of `link`'s Cell in front, with its params, added at the end of the bar when it is new. */
export function addTray(state: TrayState, link: Link, max: number = TRAY_CAP): TrayState {
	return whole(state, openTray(state, link.cell, max).state, withLink(state, link));
}

/** Take `id` out. */
export function removeTray(state: TrayState, id: string): TrayState {
	return whole(state, closeTray(state, id));
}

/** Without the Cells `shown`, which the stage has. */
export function withoutShown(state: TrayState, shown: readonly string[]): TrayState {
	return shown.reduce(removeTray, state);
}

/**
 * What softstone says after a change: opened, minimized, raised, resized, moved,
 * closed, another mode. It was not given the Cells `unseen`, which are on the
 * stage of this window and in the tray of the others, so these stay as they are.
 */
export function withStack(
	state: TrayState,
	stack: TrayStackState,
	unseen: readonly string[] = [],
): TrayState {
	const held = (id: string) => unseen.includes(id);
	return whole(
		state,
		trayStackState({
			...stack,
			order: state.order.filter((id) => held(id) || stack.order.includes(id)),
			open: [...state.open.filter(held), ...stack.open],
			side: stack.side ?? (state.side !== null && held(state.side) ? state.side : null),
		}),
	);
}

/**
 * The window of `from` shows `link` in place, as when a link in it is
 * followed: its spot in the bar, its size and its place stay. Not when it
 * isn't in the tray, or the other Cell has a window already.
 */
export function retarget(state: TrayState, from: string, link: Link): TrayState {
	const to = link.cell;
	if (!state.order.includes(from)) return state;
	if (to === from) return whole(state, state, withLink(state, link));
	if (!to || state.order.includes(to)) return state;
	const swap = (id: string) => (id === from ? to : id);
	const rekey = <T>(all: ByCell<T>): ByCell<T> =>
		Object.fromEntries(Object.entries(all).map(([id, v]) => [swap(id), v]));
	const stack = trayStackState({
		...state,
		order: state.order.map(swap),
		open: state.open.map(swap),
		side: state.side === null ? null : swap(state.side),
		front: state.front === null ? null : swap(state.front),
		sizes: rekey(state.sizes),
		positions: rekey(state.positions),
	});
	return whole(state, stack, withLink(state, link));
}

/** `id` right before `before` in the bar, null for last. */
export function moveTray(state: TrayState, id: string, before: string | null): TrayState {
	if (!state.order.includes(id) || id === before) return state;
	const order = state.order.filter((x) => x !== id);
	const at = before === null ? -1 : order.indexOf(before);
	order.splice(at < 0 ? order.length : at, 0, id);
	return sameList(order, state.order) ? state : { ...state, order };
}

/** Keep how `id` looks now. */
export function withLook(state: TrayState, id: string, look: Look): TrayState {
	const was = state.looks[id];
	const same =
		was?.name === look.name &&
		was.icon === look.icon &&
		was.kind === look.kind &&
		was.spec === look.spec;
	if (same || !state.order.includes(id)) return state;
	return { ...state, looks: { ...state.looks, [id]: look } };
}

// -- Reading what is stored ---------------------------------------------------

const MODES: readonly unknown[] = ["bottom", "side", "free"] satisfies TrayMode[];
const CORNERS: readonly unknown[] = [
	"top-left",
	"top-right",
	"bottom-left",
	"bottom-right",
] satisfies TrayCorner[];

function recordOf(x: unknown): Record<string, unknown> {
	return typeof x === "object" && x !== null && !Array.isArray(x)
		? (x as Record<string, unknown>)
		: {};
}

const isId = (x: unknown): x is string => typeof x === "string" && x !== "";
const idsOf = (x: unknown): string[] => (Array.isArray(x) ? x.filter(isId) : []);
const isNumber = (x: unknown): x is number => Number.isFinite(x);
const positive = (x: unknown): number | null => (isNumber(x) && x > 0 ? x : null);

function sizeOf(x: unknown): TraySize | null {
	const { width, height } = recordOf(x);
	const w = positive(width);
	const h = positive(height);
	return w && h ? { width: w, height: h } : null;
}

function placeOf(raw: unknown): TrayPlace | null {
	const { x, y, corner } = recordOf(raw);
	return isNumber(x) && isNumber(y) && CORNERS.includes(corner)
		? { corner: corner as TrayCorner, x, y }
		: null;
}

function paramsOf(x: unknown): Params {
	const said = Object.entries(recordOf(x));
	return Object.fromEntries(said.filter((e): e is [string, string] => typeof e[1] === "string"));
}

function lookOf(x: unknown): Look | null {
	const { name, icon, kind, spec } = recordOf(x);
	const words = [name, icon, kind, spec];
	return words.every((word) => typeof word === "string")
		? ({ name, icon, kind, spec } as Look)
		: null;
}

/** What `read` makes of the entries of `ids`, without the ones it makes nothing of. */
function each<T>(
	x: unknown,
	ids: readonly string[],
	read: (v: unknown) => T | null,
): Record<string, T> {
	const all = recordOf(x);
	const found = ids.map((id) => [id, read(all[id])] as const);
	return Object.fromEntries(found.filter((e): e is [string, T] => e[1] !== null));
}

/** The tray in a stored string, repaired. Nothing for nothing, or for what can't be read. */
export function parseTrays(raw: string | null, max: number = TRAY_CAP): TrayState {
	let data: Record<string, unknown>;
	try {
		data = recordOf(JSON.parse(raw ?? "null"));
	} catch {
		return NO_TRAYS;
	}
	const ids = idsOf(data.order);
	const stack = trayStackState({
		mode: MODES.includes(data.mode) ? (data.mode as TrayMode) : "bottom",
		order: ids,
		open: idsOf(data.open),
		side: isId(data.side) ? data.side : null,
		front: isId(data.front) ? data.front : null,
		sizes: each(data.sizes, ids, sizeOf),
		positions: each(data.positions, ids, placeOf),
		sideWidth: positive(data.sideWidth),
		bottomHeight: positive(data.bottomHeight),
	});
	const { state: fit } = trimTrays(stack, max);
	return {
		...fit,
		params: each(data.params, fit.order, paramsOf),
		looks: each(data.looks, fit.order, lookOf),
	};
}
