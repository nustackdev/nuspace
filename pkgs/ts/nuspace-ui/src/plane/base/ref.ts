// The PlaneRef, the browser half of its protocol (3): the node a plane's
// prog draws at `<shell>/ui/<slot>/<run>/<plane>` (../../slot/address.ts).
// Mirrors `nuspace/web/refs/plane`; every wire name comes from ./wire.ts.
//
// A plane is a base and its mixins, one category each:
//
//   Arrangement  props arrangement.kind (list | layout), .enabled, .rows
//                (Layout); commands arrangement.insert {ids, after},
//                .remove {ids}, .clear {} (List: its cells by change, kept
//                as the node's keyed order, ../../core/lists.ts); request
//                arrangement.reorder {rows} (Layout; a List reorder is
//                SpaceRef `move`); prop arrangement.lazy.enabled and
//                request arrangement.near_edge {edge} (a List holding a
//                window of its cells, ../arrangement/list/List.tsx)
//   Membership   props membership.add.enabled, membership.remove.enabled;
//                request membership.add {token, at, spec?} (Layout; a List
//                add is SpaceRef `create`), answered by membership.added
//   Viewport     props viewport.scroll.enabled, viewport.screen.enabled,
//                viewport.virtualize.enabled;
//                reports viewport.scrolled, viewport.resized;  commands
//                viewport.scroll_to, viewport.follow;  reads viewport.scroll,
//                viewport.size
//   View         props view.width, view.frame, view.gutter
//
// The switches are the capability record: what the browser offers follows
// from them and their combinations (`canOf`). Nothing here decides anything
// else: the props are read as they are, the events go out as they are, and
// the prog does the rest. A `protocol` major this build does not know draws
// the slot's `protocol` fallback, never a guess.
//
// The faces (./PlaneRef.tsx desktop's, ../phone/PhonePlane.tsx the phone's)
// share this; each shell registers its own under the one wire type.

import {
	type NodeHandler,
	OP_ERROR,
	type Path,
	type Props,
	type TreeNode,
} from "@nustackdev/ui-core";
import type { Edge, NodeEntry } from "@nustackdev/ui-kit";
import { emit, nodeAt, pathKey, shallowEqual, tree, useNodeSelect } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import type { Frame } from "../../cellframe/CellFrame";
import { applyListAt, type ListOp, useListIds } from "../../core/lists";
import { PLANE_WIDTHS, type PlaneWidth } from "../../design";
import { created } from "../../space/create";
import type { LayoutRow } from "./types";
import { coerceLayout } from "./types";
import { ARRANGEMENT, MEMBERSHIP, PROTOCOL, VIEW, VIEWPORT } from "./wire";

/** The PlaneRef's wire type. */
export const PLANE_REF = "Plane";

/** The arrangement a plane uses: List or Layout, null for a plane that only runs. */
export type ArrangementKind = "list" | "layout";

/** What the PlaneRef's props say, narrowed, by category. */
export type PlaneProps = {
	/** The protocol major the prog speaks; null before its first paint. */
	protocol: number | null;
	arrangement: {
		kind: ArrangementKind | null;
		/** Drag, keyboard move and resize. */
		enabled: boolean;
		/** The Layout's rows; empty for a List, whose cells are its order (`usePlaneOrder`). */
		rows: LayoutRow[];
		/** A List holds a window of its cells and asks for more near an edge. */
		lazy: boolean;
	};
	membership: { add: boolean; remove: boolean };
	/** `virtualize`: only the cells near the view are mounted. */
	viewport: { scroll: boolean; screen: boolean; virtualize: boolean };
	view: { width: PlaneWidth; frame: Frame; gutter: boolean };
};

/** What the browser offers, worked out from the switches and their combinations. */
export type Can = {
	/** Drag, keyboard move, resize. Off: the grip is the menu icon. */
	arrange: boolean;
	/** Layout: drops beside a cell make strips. */
	sides: boolean;
	/** A cell added at the end: the one `+` an append-only plane keeps. */
	append: boolean;
	/** A cell added anywhere: `+` between cells, ghost lines, slash insert, prose split. */
	insert: boolean;
	/** Delete in menus and keys, prose merge. */
	remove: boolean;
};

/** Nothing offered: a plane with no arrangement, or one locked down. */
export const CAN_NOTHING: Can = {
	arrange: false,
	sides: false,
	append: false,
	insert: false,
	remove: false,
};

/** What the browser offers for `props`. Membership needs an arrangement; insert needs both add and arrange. */
export function canOf(props: PlaneProps): Can {
	const { kind, enabled } = props.arrangement;
	if (kind === null) return CAN_NOTHING;
	const append = props.membership.add;
	return {
		arrange: enabled,
		sides: enabled && kind === "layout",
		append,
		insert: append && enabled,
		remove: props.membership.remove,
	};
}

const NO_IDS: string[] = [];

function ids(raw: unknown): string[] {
	return Array.isArray(raw) ? raw.map(String).filter(Boolean) : NO_IDS;
}

/** The ids wire rows hold, in reading order. */
export function rowIds(raw: unknown): string[] {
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

function kindOf(raw: unknown): ArrangementKind | null {
	return raw === "list" || raw === "layout" ? raw : null;
}

/** A PlaneRef's props, narrowed. Pure. */
export function coercePlane(props: Props): PlaneProps {
	const kind = kindOf(props[ARRANGEMENT.kind]);
	const layout = kind === "layout";
	const rawRows = props[ARRANGEMENT.rows];
	const width = props[VIEW.width] as PlaneWidth;
	return {
		protocol: typeof props.protocol === "number" ? props.protocol : null,
		arrangement: {
			kind,
			enabled: props[ARRANGEMENT.enabled] === true,
			rows: layout
				? coerceLayout(
						rawRows,
						rowIds(rawRows).map((id) => ({ id })),
					)
				: [],
			lazy: props[ARRANGEMENT.lazyEnabled] === true,
		},
		membership: {
			add: props[MEMBERSHIP.addEnabled] === true,
			remove: props[MEMBERSHIP.removeEnabled] === true,
		},
		viewport: {
			scroll: props[VIEWPORT.scrollEnabled] === true,
			screen: props[VIEWPORT.screenEnabled] === true,
			virtualize: props[VIEWPORT.virtualizeEnabled] === true,
		},
		view: {
			width: PLANE_WIDTHS.includes(width) ? width : "doc",
			frame: props[VIEW.frame] === "bare" ? "bare" : "full",
			gutter: props[VIEW.gutter] !== false,
		},
	};
}

/** Browser key on a PlaneRef: its List has painted, see `painted`. */
const PAINTED = "list_painted";

/**
 * The Lists cleared bare, by path key: their path, and how many frames had
 * landed when the clear did. A follower starts with a clear and its inserts
 * come next, so a clear alone says "empty" only once the frame after it lands.
 */
const clearedBare = new Map<string, { path: Path; at: number }>();
let framesHeard = 0;

function markPainted(path: Path): void {
	clearedBare.delete(pathKey(path));
	const node = nodeAt(path);
	if (node && node.props[PAINTED] !== true) tree.setProps(path, { [PAINTED]: true });
}

/**
 * One inbound frame was dispatched (../../core/connection.ts). A List cleared
 * bare in an earlier frame has painted empty: the frame after its clear
 * brought no insert.
 */
export function heardFrame(): void {
	framesHeard += 1;
	for (const { path, at } of [...clearedBare.values()]) {
		if (at < framesHeard - 1) markPainted(path);
	}
}

/**
 * Whether the PlaneRef `node` has painted: a List's first insert, or its
 * bare clear once the next frame landed (`heardFrame`); a Layout's rows; or
 * a paint with no arrangement at all. What a slot waits for before it shows
 * a new run (../../slot/PlaneBody.tsx).
 */
export function painted(node: TreeNode | null): boolean {
	if (node?.type !== PLANE_REF) return false;
	if (node.props[PAINTED] === true || node.props[ARRANGEMENT.rows] !== undefined) return true;
	return typeof node.props.protocol === "number" && node.props[ARRANGEMENT.kind] === undefined;
}

/** Whether this build reads a prog speaking `protocol`: unknown until it says. */
export function readable(protocol: number | null): boolean {
	return protocol === null || Math.trunc(protocol) === PROTOCOL;
}

/** The wire keys `coercePlane` reads. */
const KEYS = [
	"protocol",
	ARRANGEMENT.kind,
	ARRANGEMENT.enabled,
	ARRANGEMENT.rows,
	ARRANGEMENT.lazyEnabled,
	MEMBERSHIP.addEnabled,
	MEMBERSHIP.removeEnabled,
	VIEWPORT.scrollEnabled,
	VIEWPORT.screenEnabled,
	VIEWPORT.virtualizeEnabled,
	VIEW.width,
	VIEW.frame,
	VIEW.gutter,
] as const;

const NO_VALUES: unknown[] = [];

/**
 * The PlaneRef's props at `path`, narrowed. Re-renders only when a wire key
 * moves: a scroll or size kept on the node re-renders nothing here.
 */
export function usePlaneProps(path: Path): PlaneProps {
	const values = useNodeSelect(
		path,
		(n) => (n ? KEYS.map((k) => n.props[k]) : NO_VALUES),
		"node",
		shallowEqual,
	);
	return useMemo(
		() => coercePlane(Object.fromEntries(KEYS.map((k, i) => [k, values[i]]))),
		[values],
	);
}

/** A List's cells, in order: the window the prog keeps on screen. Re-renders when it moves. */
export function usePlaneOrder(path: Path): string[] {
	return useListIds(path);
}

/** Where a PlaneRef sits: the shell, its slot, the run that draws it, its plane. */
export type PlaneAt = { shell: Path; slot: string; run: string; plane: string };

/** Read the shell, slot, run and plane off a PlaneRef's path (`<shell>/ui/<slot>/<run>/<plane>`). */
export function planeAt(path: Path): PlaneAt {
	return {
		shell: path.slice(0, -4),
		slot: path.at(-3) ?? "",
		run: path.at(-2) ?? "",
		plane: path.at(-1) ?? "",
	};
}

// -- Events -------------------------------------------------------------------

/** Every PlaneRef event (requests and reports), with its fields. */
export type PlaneEvents = {
	/** Layout: the whole new rows, after a drag, a resize or a keyboard move. */
	[ARRANGEMENT.reorder]: { rows: LayoutRow[] };
	/** Layout: a new cell where the token sits in `at`, the rows. Answered by `membership.added`. */
	[MEMBERSHIP.add]: { token: string; at: LayoutRow[]; spec?: string };
	/** List: the view came near an edge of the cells it holds, once per batch there. */
	[ARRANGEMENT.nearEdge]: { edge: Edge };
	/** Where the body is scrolled to, throttled. */
	[VIEWPORT.scrolled]: ScrollState;
	/** How big the body is on screen. */
	[VIEWPORT.resized]: SizeState;
};

/** Send one PlaneRef event: dropped unless its prog listens. */
export function emitPlane<K extends keyof PlaneEvents>(
	path: Path,
	event: K,
	fields: PlaneEvents[K],
): void {
	emit(path, event, fields as Record<string, unknown>);
}

// -- Commands and reads ---------------------------------------------------------

export type ScrollTo = "top" | "bottom" | "cell";

/** A one shot `viewport.scroll_to`, applied once per `seq`. */
export type ScrollCommand = { to: ScrollTo; cell: string; smooth: boolean; seq: string };

export type Follow = "none" | "bottom";

/** Where the body is scrolled to. */
export type ScrollState = { top: number; height: number; max: number };
export type SizeState = { w: number; h: number };

/** Browser side keys on the node: where a command lands, and what the prog reads. */
const COMMAND = "scroll_command";
const FOLLOW = "follow_mode";
const APPLIED = "scroll_applied";
const SCROLL_STATE = "scroll_state";
const SIZE_STATE = "size_state";

/** A `viewport.scroll_to` payload as a command, null when it is malformed. */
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

/** A `viewport.follow` payload's mode. */
export function coerceFollow(raw: unknown): Follow {
	const p = (raw ?? {}) as Record<string, unknown>;
	return p.mode === "bottom" ? "bottom" : "none";
}

/** The PlaneRef node type, faced by `component`: one per shell. */
export function planeEntry(component: NodeEntry["component"]): NodeEntry {
	const listed =
		(op: ListOp): NodeHandler =>
		(ctx, payload) => {
			const why = applyListAt(ctx.path, op, payload);
			if (why) {
				ctx.send(OP_ERROR, { code: "payload_invalid", message: `${op}: ${why}` }, ctx.frame.id);
				return;
			}
			if (nodeAt(ctx.path)?.props[PAINTED] === true) return;
			if (op === "insert") markPainted(ctx.path);
			else if (op === "clear")
				clearedBare.set(pathKey(ctx.path), { path: ctx.path, at: framesHeard });
		};
	return {
		component,
		handlers: {
			[ARRANGEMENT.insert]: listed("insert"),
			[ARRANGEMENT.remove]: listed("remove"),
			[ARRANGEMENT.clear]: listed("clear"),
			[VIEWPORT.scrollTo]: (ctx, payload) => {
				const cmd = coerceScroll(payload);
				if (!cmd) return;
				ctx.update((props) => {
					if ((props[COMMAND] as ScrollCommand | undefined)?.seq !== cmd.seq) props[COMMAND] = cmd;
				});
			},
			[VIEWPORT.follow]: (ctx, payload) => {
				const mode = coerceFollow(payload);
				ctx.update((props) => {
					props[FOLLOW] = mode;
				});
			},
			[MEMBERSHIP.added]: (_ctx, payload) => {
				const p = (payload ?? {}) as Record<string, unknown>;
				created(String(p.token ?? ""), String(p.id ?? ""), String(p.name ?? ""));
			},
		},
		reads: {
			[VIEWPORT.scroll]: (props) => props[SCROLL_STATE] ?? null,
			[VIEWPORT.size]: (props) => props[SIZE_STATE] ?? null,
		},
	};
}

/** One prop of the node, re-rendering only when it moves. */
function useOwnProp<T>(path: Path, key: string, fallback: T): T {
	return useNodeSelect(path, (n) => (n?.props[key] as T | undefined) ?? fallback);
}

/** The last `viewport.scroll_to`, null for none. */
export function usePlaneCommand(path: Path): ScrollCommand | null {
	return useOwnProp<ScrollCommand | null>(path, COMMAND, null);
}

/** Whether the body follows its end. */
export function usePlaneFollow(path: Path): Follow {
	return useOwnProp<unknown>(path, FOLLOW, "none") === "bottom" ? "bottom" : "none";
}

/** The `seq` of the command applied last, so a remount applies none twice. */
export function usePlaneApplied(path: Path): string | null {
	return useOwnProp<string | null>(path, APPLIED, null);
}

function keep(path: Path, key: string, value: unknown): void {
	if (!nodeAt(path)) return;
	tree.setProps(path, { [key]: value });
}

/** Keep on the node that `seq` was applied. */
export function markApplied(path: Path, seq: string): void {
	if (nodeAt(path)?.props[APPLIED] !== seq) keep(path, APPLIED, seq);
}

/** Keep the scroll where the prog reads it. */
export function keepScroll(path: Path, state: ScrollState): void {
	keep(path, SCROLL_STATE, state);
}

/** Keep the size where the prog reads it. */
export function keepSize(path: Path, state: SizeState): void {
	keep(path, SIZE_STATE, state);
}
