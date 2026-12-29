// The node of a PageRun, as the editor reads it: what the Page writes on it,
// and what the browser keeps on it. Every name on the wire is from
// ../core/wire.ts, and what the browser tells the Page goes out through
// `emitPage` there.
//
//   the rows      the Blocks, in order
//   the kind      what a person can do (`can`), how the Page looks (`view`),
//                 and what the program hears of the viewport. Said once,
//                 before the first rows
//   the viewport  the last scroll command and the follow mode, and what the
//                 program reads: the scroll and the size reported last

import type { Path, Props } from "@nustackdev/ui-core";
import { type NodeEntry, nodeAt, shallowEqual, tree, useNodeSelect } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { added } from "../core/answers";
import {
	BLOCK_ADDED,
	type Follow,
	type Frame,
	MEMBERSHIP,
	ROWS,
	type Row,
	type ScrollCommand,
	type ScrollState,
	type SizeState,
	VIEW,
	VIEWPORT,
	type Width,
} from "../core/wire";

// -- The rows -----------------------------------------------------------------

/** The Blocks a wire list of rows names, each once. */
function blocksOf(rows: unknown): string[] | null {
	if (!Array.isArray(rows)) return null;
	const named = (rows as Row[]).filter((r) => r?.kind === "block" && r.block);
	return [...new Set(named.map((r) => r.block))];
}

/** The ids of the Blocks on the Page at `path`, in order. Null until it has drawn. A new list only when they move. */
export function usePageRows(path: Path): readonly string[] | null {
	return useNodeSelect(path, (n) => blocksOf(n?.props[ROWS]), "node", shallowEqual);
}

// -- The kind -----------------------------------------------------------------

/** What a person can do with the Blocks of a Page. */
export type Can = {
	/** Input lines, the `+`, the `/` menu, the prose split. */
	add: boolean;
	/** Delete in the menu and by key, the prose merge. */
	remove: boolean;
};

export type Kind = {
	can: Can;
	view: { width: Width; frame: Frame; gutter: boolean };
	/** `virtualize`: only the Blocks near the view are drawn. */
	viewport: { scroll: boolean; screen: boolean; virtualize: boolean };
};

const WIDTHS: readonly unknown[] = ["doc", "board", "full"] satisfies Width[];

/** The props of a PageRun as its kind. Pure. */
export function coerceKind(props: Props): Kind {
	const width = props[VIEW.width];
	return {
		can: {
			add: props[MEMBERSHIP.addEnabled] === true,
			remove: props[MEMBERSHIP.removeEnabled] === true,
		},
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
	...Object.values(MEMBERSHIP),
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
			[BLOCK_ADDED]: added,
			[VIEWPORT.scrollTo]: (ctx, payload) => {
				const cmd = coerceScroll(payload);
				if (!cmd) return;
				ctx.update((props) => {
					if ((props[COMMAND] as ScrollCommand | undefined)?.seq !== cmd.seq) props[COMMAND] = cmd;
				});
			},
			// Over the prop of that name, which says how the Page begins.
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
