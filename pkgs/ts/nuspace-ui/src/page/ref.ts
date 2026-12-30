// The node of a PageRun, as the editor reads it: what the Page writes on it,
// and what the browser keeps on it. Every name on the wire is from
// ../core/wire.ts, and what the browser tells the Page goes out through
// `emitPage` there.
//
//   the rows      where the Blocks sit, from top to bottom. A Layout sends
//                 them, those of a List are its Blocks, which come by change
//   the kind      how they sit, what a person can do (`canOf`), how the Page
//                 looks (`view`), and what the program hears of the viewport.
//                 Said before the first rows, and again when it changes
//   the viewport  the last scroll command and the follow mode, and what the
//                 program reads: the scroll and the size reported last

import { type NodeHandler, OP_ERROR, type Path, type Props } from "@nustackdev/ui-core";
import { type NodeEntry, nodeAt, shallowEqual, tree, useNodeSelect } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { added, refused } from "../core/answers";
import { afterNextFrame } from "../core/frames";
import {
	ARRANGEMENT,
	type Follow,
	type Frame,
	LISTED,
	MEMBERSHIP,
	REFUSED,
	type Row,
	type ScrollCommand,
	type ScrollState,
	type SizeState,
	VIEW,
	VIEWPORT,
	type Width,
} from "../core/wire";
import { coerceRows } from "./layout/model";

// -- The rows -----------------------------------------------------------------

const NO_ROWS: readonly Row[] = [];

/** The rows of the Page at `path`. Null until it has drawn, and none of one with no arrangement. */
export function usePageRows(path: Path): readonly Row[] | null {
	const { kind, rows, listed } = useNodeSelect(
		path,
		(n) => ({
			kind: n?.props[ARRANGEMENT.kind],
			rows: n?.props[ARRANGEMENT.rows],
			listed: n?.props[LISTED] as string[] | undefined,
		}),
		"node",
		shallowEqual,
	);
	return useMemo(() => {
		if (kind === "layout") return rows === undefined ? null : coerceRows(rows);
		if (kind === "list") return listed?.map((block) => ({ kind: "block", block })) ?? null;
		return kind === "none" ? NO_ROWS : null;
	}, [kind, rows, listed]);
}

/**
 * One change of a List, on the Blocks that are there. An `insert` after one
 * that isn't is none that can be made: null.
 */
export function applyList(
	there: readonly string[],
	change: string,
	payload: unknown,
): string[] | null {
	const { ids = [], after = "" } = (payload ?? {}) as { ids?: string[]; after?: string };
	if (change === ARRANGEMENT.clear) return [];
	const moved = new Set(ids);
	const rest = there.filter((id) => !moved.has(id));
	if (change === ARRANGEMENT.remove) return rest;
	const at = after ? rest.indexOf(after) + 1 : 0;
	if (after && !at) return null;
	rest.splice(at, 0, ...moved);
	return rest;
}

/**
 * The handler of `change`. A List shows from its first `insert` on. One that is
 * cleared before that is empty once the next frame brought nothing either.
 */
const listed =
	(change: string): NodeHandler =>
	(ctx, payload) => {
		const there = nodeAt(ctx.path)?.props[LISTED] as string[] | undefined;
		if (!there && change === ARRANGEMENT.clear)
			afterNextFrame(() => {
				const node = nodeAt(ctx.path);
				if (node && !node.props[LISTED]) tree.setProps(ctx.path, { [LISTED]: [] });
			});
		if (!there && change !== ARRANGEMENT.insert) return;
		const next = applyList(there ?? [], change, payload);
		if (next) {
			ctx.update((props) => {
				props[LISTED] = next;
			});
			return;
		}
		const message = `${change}: the Block to go after isn't there`;
		ctx.send(OP_ERROR, { code: "payload_invalid", message }, ctx.frame.id);
	};

// -- The kind -----------------------------------------------------------------

/** How the Blocks sit, null for a Page that only runs them. */
export type Arrangement = "list" | "layout" | null;

/** What a person can do with the Blocks of a Page. */
export type Can = {
	/** Drag, move by key, resize. Without it the grip only opens the menu. */
	arrange: boolean;
	/** Drop beside a Block, which makes columns. */
	sides: boolean;
	/** Add one at the end, on the line there. */
	append: boolean;
	/** Add one anywhere: the `+`, lines between Blocks, the prose split. */
	insert: boolean;
	/** Delete in the menu and by key, the prose merge, and take one to another Page. */
	remove: boolean;
};

export type Kind = {
	arrangement: Arrangement;
	/** Of a List: only a part of its Blocks is there. */
	lazy: boolean;
	can: Can;
	view: { width: Width; frame: Frame; gutter: boolean };
	/** `virtualize`: only the Blocks near the view are drawn. */
	viewport: { scroll: boolean; screen: boolean; virtualize: boolean };
};

const WIDTHS: readonly unknown[] = ["doc", "board", "full"] satisfies Width[];

/** What the switches come to together: with no arrangement nothing, and adding anywhere needs it on. */
export function canOf(arrangement: Arrangement, props: Props): Can {
	const on = (name: string) => arrangement !== null && props[name] === true;
	const arrange = on(ARRANGEMENT.enabled);
	const append = on(MEMBERSHIP.addEnabled);
	return {
		arrange,
		sides: arrange && arrangement === "layout",
		append,
		insert: append && arrange,
		remove: on(MEMBERSHIP.removeEnabled),
	};
}

/** The props of a PageRun as its kind. Pure. */
export function coerceKind(props: Props): Kind {
	const width = props[VIEW.width];
	const kind = props[ARRANGEMENT.kind];
	const arrangement = kind === "list" || kind === "layout" ? kind : null;
	return {
		arrangement,
		lazy: arrangement === "list" && props[ARRANGEMENT.lazyEnabled] === true,
		can: canOf(arrangement, props),
		view: {
			width: WIDTHS.includes(width) ? (width as Width) : "doc",
			frame: props[VIEW.frame] === "bare" ? "bare" : "full",
			gutter: props[VIEW.gutter] !== false,
		},
		viewport: {
			scroll: props[VIEWPORT.scrollEnabled] === true,
			screen: props[VIEWPORT.screenEnabled] === true,
			virtualize: props[VIEWPORT.virtualizeEnabled] === true,
		},
	};
}

/** The props `coerceKind` reads. */
const KEYS = [
	ARRANGEMENT.kind,
	ARRANGEMENT.enabled,
	ARRANGEMENT.lazyEnabled,
	MEMBERSHIP.addEnabled,
	MEMBERSHIP.removeEnabled,
	...Object.values(VIEW),
	VIEWPORT.scrollEnabled,
	VIEWPORT.screenEnabled,
	VIEWPORT.virtualizeEnabled,
];

/** The kind of the Page at `path`. A scroll or a size kept on the node renders nothing here. */
export function usePageKind(path: Path): Kind {
	const values = useNodeSelect(path, (n) => KEYS.map((k) => n?.props[k]), "node", shallowEqual);
	return useMemo(
		() => coerceKind(Object.fromEntries(KEYS.map((k, i) => [k, values[i]]))),
		[values],
	);
}

// -- The viewport -------------------------------------------------------------

/** What only the browser writes on the node: where a command lands, and what the program reads. */
const COMMAND = "scroll_command";
const APPLIED = "scroll_applied";
const SCROLL_STATE = "scroll_state";
const SIZE_STATE = "size_state";

/** A `viewport.scroll_to` payload as a command, null when it is malformed. */
export function coerceScroll(raw: unknown): ScrollCommand | null {
	const p = (raw ?? {}) as Record<string, unknown>;
	const to = p.to;
	if (to !== "top" && to !== "bottom" && to !== "block") return null;
	const seq = typeof p.seq === "string" || typeof p.seq === "number" ? String(p.seq) : "";
	if (!seq) return null;
	const block = typeof p.block === "string" ? p.block : "";
	if (to === "block" && !block) return null;
	return { to, block, smooth: p.smooth === true, seq };
}

const coerceFollow = (mode: unknown): Follow => (mode === "bottom" ? "bottom" : "none");

/** The PageRun node type, drawn by `component`. */
export function pageEntry(component: NodeEntry["component"]): NodeEntry {
	return {
		component,
		handlers: {
			[MEMBERSHIP.added]: added,
			[REFUSED]: refused,
			[ARRANGEMENT.insert]: listed(ARRANGEMENT.insert),
			[ARRANGEMENT.remove]: listed(ARRANGEMENT.remove),
			[ARRANGEMENT.clear]: listed(ARRANGEMENT.clear),
			[VIEWPORT.scrollTo]: (ctx, payload) => {
				const cmd = coerceScroll(payload);
				if (!cmd) return;
				ctx.update((props) => {
					if ((props[COMMAND] as ScrollCommand | undefined)?.seq !== cmd.seq) props[COMMAND] = cmd;
				});
			},
			[VIEWPORT.follow]: (ctx, payload) => {
				const { mode } = (payload ?? {}) as Record<string, unknown>;
				ctx.update((props) => {
					props[VIEWPORT.follow] = coerceFollow(mode);
				});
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
export function usePageCommand(path: Path): ScrollCommand | null {
	return useOwnProp<ScrollCommand | null>(path, COMMAND, null);
}

/** Whether the Page follows its end. */
export function usePageFollow(path: Path): Follow {
	return coerceFollow(useOwnProp<unknown>(path, VIEWPORT.follow, "none"));
}

/** The `seq` of the command applied last, so a remount applies none twice. */
export function usePageApplied(path: Path): string | null {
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

/** Keep the scroll where the program reads it. */
export function keepScroll(path: Path, state: ScrollState): void {
	keep(path, SCROLL_STATE, state);
}

/** Keep the size where the program reads it. */
export function keepSize(path: Path, state: SizeState): void {
	keep(path, SIZE_STATE, state);
}
