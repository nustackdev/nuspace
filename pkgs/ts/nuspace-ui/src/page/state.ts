// The editor state of a Page, owned by the browser.
//
// Caret intent, selected Blocks, the input lines, the `/` menu. The server
// never sees any of it and none of it survives a reload. It lives on the
// PageRun's own node, in its `local` prop (../core/local.ts), so a keystroke
// in one Page copies no other's state. The editor prunes it when a Block it
// names leaves the Page (./Page.tsx).

import type { Path } from "@nustackdev/ui-core";
import { type FocusAt, nodeAt } from "@nustackdev/ui-kit";
import { LOCAL, patchLocal, useLocal } from "../core/local";

/**
 * Where the caret should land next, parked until the Block can take it.
 *
 * It is consumed when the Block's markdown editor hands its handle
 * (./focus/useEditors.ts). A Block made a moment ago has none yet, so the
 * request simply waits: there is no timeout, and Escape in the line that fed
 * it drops it.
 *
 * Text and markdown ride along. `markdown` is appended to the document before
 * it is focused, `text` is typed in after, as the person's own keystrokes, so
 * it saves like any edit. A hook that wants the handle that took it is not
 * serialisable, so it is kept beside this state by `id`
 * (./focus/useFocusRouting.ts), never in it.
 */
export type FocusReq = {
	/** Names the request, and the hook kept beside it, if any. */
	id: number;
	/** The Block, or the token of an add not answered yet. */
	blockId: string;
	at: FocusAt;
	/** Appended to the document before it is focused. */
	markdown?: string;
	/** Typed into the document once it has the caret, as if at the keyboard. */
	text?: string;
	/**
	 * It takes the caret when consumed. Dropped to false once the person put
	 * the caret somewhere else meanwhile: what it carries still lands, the
	 * caret stays where they put it.
	 */
	pull: boolean;
	/** The markdown editor takes commands: it is consumed once the Block is drawn. */
	ready: boolean;
	/**
	 * The input line feeding it, which shows `text` and takes the keys typed
	 * meanwhile until it lands.
	 */
	line?: InputLine;
};

/** The two input lines a Page can have: always one at the end, at most one summoned. */
export type InputLine = "end" | "summoned";

export type SlashState = {
	/** The Block the line it is open on sits after. Null at the top. */
	blockId: string | null;
	query: string;
	/** The line's input, which the menu stays pinned to while the page scrolls. */
	anchor: HTMLElement;
	index: number;
};

export type EditorState = {
	/** Focus requests waiting for their Block, oldest first. At most one pulls. */
	requests: FocusReq[];
	selected: string[];
	/** Where a selection extended with Shift started. */
	anchor: string | null;
	slash: SlashState | null;
	/**
	 * The transient input line, by the Block it sits after, null at the top.
	 *
	 * Summoned by a gutter `+`, or by a sugar; it resolves into a Block or
	 * goes away the moment it loses focus. At most one exists, because it is
	 * one slot and not a set: summoning a second blurs the first, which
	 * dismisses it. The line at the end is NOT here: it is always there.
	 *
	 * `replace` makes it a stand-in: it sits in place of that Block, which
	 * hides while it is up, opens with the menu open, and a pick replaces the
	 * Block. Put away with nothing picked, the Block comes back as it was.
	 */
	ghost: { after: string | null; replace?: string } | null;
	/**
	 * Blocks removed from here that the Page has not dropped yet: hidden until
	 * it does, so a replaced Block never flashes back for a round trip.
	 */
	leaving: string[];
	/**
	 * Text an input line holds again, by line: what it had fed a new Block
	 * that turned out never to take it. Plain typing in the line from here;
	 * the next key goes on from it.
	 */
	held: Partial<Record<InputLine, string>>;
};

export const EMPTY_EDITOR: EditorState = {
	requests: [],
	selected: [],
	anchor: null,
	slash: null,
	ghost: null,
	leaving: [],
	held: {},
};

export type EditorPatch = Partial<EditorState> | ((e: EditorState) => Partial<EditorState>);

/** Let go of everything that names a Block that left the Page. */
export function pruneEditor(e: EditorState, left: ReadonlySet<string>): Partial<EditorState> {
	const stays = (id: string | null) => id === null || !left.has(id);
	return {
		requests: e.requests.filter((r) => stays(r.blockId)),
		selected: e.selected.filter(stays),
		anchor: stays(e.anchor) ? e.anchor : null,
		leaving: e.leaving.filter(stays),
		slash: e.slash && stays(e.slash.blockId) ? e.slash : null,
		ghost: e.ghost && stays(e.ghost.after) ? e.ghost : null,
	};
}

/** The editor state of the Page at `page`. */
export function useEditorState(page: Path): EditorState {
	return useLocal(page, EMPTY_EDITOR);
}

/** The editor state as it is now, outside a render: for a handler that
 *  patched a moment ago and must not act on the render's copy. */
export function readEditor(page: Path): EditorState {
	return (nodeAt(page)?.props[LOCAL] as EditorState | undefined) ?? EMPTY_EDITOR;
}

export function patchEditor(page: Path, patch: EditorPatch): void {
	patchLocal<EditorState>(page, EMPTY_EDITOR, patch);
}
