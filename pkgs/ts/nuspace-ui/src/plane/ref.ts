// The PlaneRef, the browser half of its protocol: the node a plane's prog
// draws at `<shell>/ui/<slot>/<plane>` (../slot/address.ts). Mirrors
// `nuspace/web/refs/plane`.
//
// One ref, one class carrying every mixin; the prog says which it uses in
// `caps`. A mixin is a small protocol:
//
//   props     the prog writes them (`write`, a full replace per key): what
//             the plane draws and which interactions it offers
//   events    the UI sends them (`emit`, watch gated): what the person did
//   commands  the prog sends them (their own frame op): what the UI does
//   state     the prog reads it (`read`): what the browser alone knows
//
//   base       props protocol, caps, width, frame, editable;  event prop
//   List       props cells (core order, maybe a window of it), more_before,
//              more_after;  events near_start, near_end;  reorder is a
//              SpaceRef `move`
//   Layout     props layout (rows);  event layout {layout}
//   Edit       event add {token, at, spec?} (Layout only);  command created
//   Scrollbar  event scroll {top, height, max};  commands scroll_to, follow;
//              state scroll
//   Screen     event size {w, h};  state size
//
// List or Layout, exactly one: the arrangement owns its reorder and decides
// where Edit's add writes. Nothing here decides anything: the props are
// read as they are, the events go out as they are, and the prog does the
// rest. A `protocol` major this build does not know draws the slot's
// `protocol` fallback, never a guess.
//
// The faces (./PlaneRef.tsx desktop's, ./phone/PhonePlane.tsx the phone's)
// share this; each shell registers its own under the one wire type.

import type { Path, Props } from "@nustackdev/ui-core";
import type { NodeEntry } from "@nustackdev/ui-kit";
import { emit, nodeAt, tree, useProps } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import type { Frame } from "../cellframe/CellFrame";
import { PLANE_WIDTHS, type PlaneWidth } from "../design";
import { created } from "../space/create";
import type { LayoutRow } from "./types";
import { coerceLayout } from "./types";

/** The PlaneRef's wire type. */
export const PLANE_REF = "Plane";

/** The protocol major this build reads. */
export const PROTOCOL = 1;

/** Every capability a prog may name in `caps`. */
export const CAPS = ["list", "layout", "edit", "scrollbar", "screen"] as const;

export type Cap = (typeof CAPS)[number];

/** What the PlaneRef's props say, narrowed. */
export type PlaneProps = {
	/** The protocol major the prog speaks; null before its first paint. */
	protocol: number | null;
	caps: ReadonlySet<Cap>;
	width: PlaneWidth;
	frame: Frame;
	/** The lock: false hides every editing affordance, the mixins stay. */
	editable: boolean;
	/** The ids shown, in the order drawn: the List's (maybe a window of core order), else the layout's reading order. */
	cells: string[];
	/** The Layout's rows, reconciled to `cells`; one row per cell for a List. */
	layout: LayoutRow[];
	/** List: core order runs on before the first id shown. */
	more_before: boolean;
	/** List: core order runs on after the last id shown. */
	more_after: boolean;
};

const NO_IDS: string[] = [];

function ids(raw: unknown): string[] {
	return Array.isArray(raw) ? raw.map(String).filter(Boolean) : NO_IDS;
}

/** The ids a wire layout holds, in reading order. */
function layoutIds(raw: unknown): string[] {
	const out: string[] = [];
	for (const r of Array.isArray(raw) ? raw : []) {
		if (!r || typeof r !== "object") continue;
		const row = r as Record<string, unknown>;
		if (row.kind === "cell" && typeof row.cell === "string") out.push(row.cell);
		else if (row.kind === "strip" && Array.isArray(row.columns))
			for (const c of row.columns)
				for (const id of ids((c as Record<string, unknown> | null)?.cells)) out.push(id);
	}
	return out;
}

/** A PlaneRef's props, narrowed. Pure. */
export function coercePlane(props: Props): PlaneProps {
	const caps = new Set<Cap>();
	for (const c of Array.isArray(props.caps) ? props.caps : [])
		if ((CAPS as readonly string[]).includes(String(c))) caps.add(c as Cap);
	const layoutOn = caps.has("layout");
	const cells =
		layoutOn && !Array.isArray(props.cells) ? layoutIds(props.layout) : ids(props.cells);
	const live = cells.map((id) => ({ id }));
	return {
		protocol: typeof props.protocol === "number" ? props.protocol : null,
		caps,
		width: PLANE_WIDTHS.includes(props.width as PlaneWidth) ? (props.width as PlaneWidth) : "doc",
		frame: props.frame === "bare" ? "bare" : "full",
		editable: props.editable === true,
		cells,
		layout: layoutOn
			? coerceLayout(props.layout, live)
			: live.map((c) => ({ kind: "cell", cell: c.id })),
		more_before: props.more_before === true,
		more_after: props.more_after === true,
	};
}

/** Whether this build reads a prog speaking `protocol`: unknown until it says. */
export function readable(protocol: number | null): boolean {
	return protocol === null || Math.trunc(protocol) === PROTOCOL;
}

/** The PlaneRef's props at `path`, narrowed, kept while the wire keys do not move. */
export function usePlaneProps(path: Path): PlaneProps {
	const p = useProps(path);
	const { protocol, caps, width, frame, editable, cells, layout, more_before, more_after } = p;
	return useMemo(
		() =>
			coercePlane({
				protocol,
				caps,
				width,
				frame,
				editable,
				cells,
				layout,
				more_before,
				more_after,
			}),
		[protocol, caps, width, frame, editable, cells, layout, more_before, more_after],
	);
}

/** Where a PlaneRef sits: the shell, its slot, its plane. */
export type PlaneAt = { shell: Path; slot: string; plane: string };

/** Read the shell, slot and plane off a PlaneRef's path (`<shell>/ui/<slot>/<plane>`). */
export function planeAt(path: Path): PlaneAt {
	return { shell: path.slice(0, -3), slot: path.at(-2) ?? "", plane: path.at(-1) ?? "" };
}

// -- Events -------------------------------------------------------------------

/** Every PlaneRef event, with its fields. */
export type PlaneEvents = {
	/** A kept prop edited (the plane menu's view group). */
	prop: { name: string; value: unknown };
	/** Layout: the whole new rows, after a drag, a resize or a keyboard move. */
	layout: { layout: LayoutRow[] };
	/** List: the first shown is near the top while there is more before it. */
	near_start: Record<string, never>;
	/** List: the last shown is near the end while there is more after it. */
	near_end: Record<string, never>;
	/** Edit under Layout: a new cell where the token sits in `at`, the rows. Answered by `created`. */
	add: { token: string; at: LayoutRow[]; spec?: string };
	/** Scrollbar: where the body is scrolled to, throttled. */
	scroll: ScrollState;
	/** Screen: how big the body is on screen. */
	size: SizeState;
};

/** Send one PlaneRef event: dropped unless its prog listens. */
export function emitPlane<K extends keyof PlaneEvents>(
	path: Path,
	event: K,
	fields: PlaneEvents[K],
): void {
	emit(path, event, fields as Record<string, unknown>);
}

// -- Commands and state ---------------------------------------------------------

export type ScrollTo = "top" | "bottom" | "cell";

/** A one shot `scroll_to`, applied once per `seq`. */
export type ScrollCommand = { to: ScrollTo; cell: string; smooth: boolean; seq: string };

export type Follow = "none" | "bottom";

export type ScrollState = { top: number; height: number; max: number };
export type SizeState = { w: number; h: number };

/** The props a command lands in, and the ones the browser keeps for the prog to read. */
const COMMAND = "command";
const FOLLOW = "follow";
const SCROLLED = "scrolled";
const SCROLL_STATE = "scroll_state";
const SIZE_STATE = "size_state";

/** A `scroll_to` payload as a command, null when it is malformed. */
export function coerceScroll(raw: unknown): ScrollCommand | null {
	const p = (raw ?? {}) as Record<string, unknown>;
	const to = p.to;
	if (to !== "top" && to !== "bottom" && to !== "cell") return null;
	const seq = typeof p.seq === "string" || typeof p.seq === "number" ? String(p.seq) : "";
	if (!seq) return null;
	const cell = typeof p.cell === "string" ? p.cell : "";
	if (to === "cell" && !cell) return null;
	return { to, cell, smooth: p.smooth === true, seq };
}

export function coerceFollow(raw: unknown): Follow {
	const p = (raw ?? {}) as Record<string, unknown>;
	return p.mode === "bottom" ? "bottom" : "none";
}

/** The PlaneRef node type, faced by `component`: one per shell. */
export function planeEntry(component: NodeEntry["component"]): NodeEntry {
	return {
		component,
		handlers: {
			scroll_to: (ctx, payload) => {
				const cmd = coerceScroll(payload);
				if (!cmd) return;
				ctx.update((props) => {
					if ((props[COMMAND] as ScrollCommand | undefined)?.seq !== cmd.seq) props[COMMAND] = cmd;
				});
			},
			follow: (ctx, payload) => {
				const mode = coerceFollow(payload);
				ctx.update((props) => {
					props[FOLLOW] = mode;
				});
			},
			created: (_ctx, payload) => {
				const p = (payload ?? {}) as Record<string, unknown>;
				created(String(p.token ?? ""), String(p.id ?? ""), String(p.name ?? ""));
			},
		},
		reads: {
			scroll: (props) => props[SCROLL_STATE] ?? null,
			size: (props) => props[SIZE_STATE] ?? null,
		},
	};
}

/** The last `scroll_to`, null for none. */
export function usePlaneCommand(path: Path): ScrollCommand | null {
	return (useProps(path)[COMMAND] as ScrollCommand | undefined) ?? null;
}

/** Whether the body follows its end. */
export function usePlaneFollow(path: Path): Follow {
	return useProps(path)[FOLLOW] === "bottom" ? "bottom" : "none";
}

/** The `seq` of the command applied last, so a remount applies none twice. */
export function usePlaneScrolled(path: Path): string | null {
	return (useProps(path)[SCROLLED] as string | undefined) ?? null;
}

function keep(path: Path, key: string, value: unknown): void {
	if (!nodeAt(path)) return;
	tree.getState().setProps(path, { [key]: value });
}

/** Keep on the node that `seq` was applied. */
export function markScrolled(path: Path, seq: string): void {
	if (nodeAt(path)?.props[SCROLLED] !== seq) keep(path, SCROLLED, seq);
}

/** Keep the scroll where the prog reads it. */
export function keepScroll(path: Path, state: ScrollState): void {
	keep(path, SCROLL_STATE, state);
}

/** Keep the size where the prog reads it. */
export function keepSize(path: Path, state: SizeState): void {
	keep(path, SIZE_STATE, state);
}
