// The one surface of a Page's editor: what a sugar set acts through.
//
// The core is kind-blind. It knows Blocks in order, the classes of each, and
// the interaction state it owns (./state.ts): selection, focus requests, the
// input lines, the menu. Everything a layer above may do to a Page is here and
// nowhere else, so a sugar never reaches past it into the core's hooks, and
// the core never learns what a sugar does with it.
//
// Every write to structure is an event the Page hears (../core/wire.ts), an
// add with a token answered with the id of the new Block, so the caret aims at
// a known Block rather than one guessed from a position.
//
// `PageModel` is what the core's own hooks share. Not part of the surface:
// sugar never sees it.

import type { FocusAt, MarkdownHandle } from "@softstone/ui/markdown";
import type * as React from "react";
import type { Row } from "../core/wire";
import type { Block } from "./blocks";
import type { Arrangement, Can } from "./ref";
import type { EditorPatch, EditorState } from "./state";

/** Which way the caret goes over the edge of a Block or a line. */
export type Dir = "up" | "down";

/** Where a new Block goes: after that one, at the top when null. */
export type Place = { after: string | null };

/** Blocks out of sight, waiting on their remove (`PageApi.withdraw`). */
export type Withdrawal = { remove(): void; restore(): void };

/**
 * Where the caret goes. A Block's markdown editor at an edge, under a screen x
 * on its first or last line, or where its own caret already is ("kept"); or
 * the input line at the end.
 */
export type FocusTarget = { block: string; at: FocusAt } | "end line";

/**
 * What the caret meets leaving a Block one way, as the Page is now. Kind
 * blind: which classes the Block there has is the asker's to look up.
 */
export type Beside = {
	/** The next Block that way, past any being removed. Null when there is none. */
	block: string | null;
	/** An input line sits in between: the summoned one, or the end line under the last Block. */
	line: boolean;
};

/** A focus request for a Block being made, and what it carries. */
export type FocusRequest = {
	at: FocusAt;
	/** Typed in once the editor has the caret, as the person's own keys. */
	text?: string;
	/** Appended to the document before it is focused. */
	markdown?: string;
	/** Hears the request consumed, with the handle that took it. */
	landed?: (doc: MarkdownHandle) => void;
};

export interface PageApi {
	// -- read
	/** What the kind of the Page lets a person do. A sugar declines what is off. */
	readonly can: Can;
	/** The Blocks in order, each with its classes. */
	readonly blocks: readonly Pick<Block, "id" | "classes">[];
	/** A Block's position, -1 when it is not there. */
	index(id: string): number;
	/** The handle of the Block's markdown editor, from softstone. Null while it takes no commands. */
	editor(id: string): MarkdownHandle | null;
	/** The Recipe that writes `cls`, null when there is none. */
	writer(cls: string): string | null;
	/** What is next to Block `id` that way: a Block, an input line. */
	beside(id: string, dir: Dir): Beside;

	// -- structure: every write is an event
	/**
	 * A Block made by `recipe` at `at`. With `focus`, the request (and what it
	 * carries) waits for its markdown editor; without, the Block is landed on
	 * selected.
	 */
	create(at: Place, recipe: string, focus?: FocusRequest): void;
	/**
	 * The one way to remove. The Blocks go (hidden until the Page drops them)
	 * and the caret goes to `focus`. Left out, the Block above the first one is
	 * selected.
	 */
	remove(ids: string[], focus?: FocusTarget): void;
	/**
	 * `remove` in two steps, for one that must wait on something else landing
	 * first. The Blocks go out of sight now, focus and selection left where
	 * they are; then `remove` sends it, or `restore` brings them back as they
	 * were. Either, once.
	 */
	withdraw(ids: string[]): Withdrawal;

	// -- focus and selection: local state only
	/** A focus request, taken up when the Block is ready. */
	focus(target: FocusTarget): void;
	/** Select these Blocks, extended from `anchor` (the first by default). */
	select(ids: string[], anchor?: string): void;

	// -- input line and menu
	/** An input line after `after` (null: the top), the caret in it. Escape goes to `home`. */
	openInput(after: string | null, home?: FocusTarget): void;
	/** The menu in that Block's place: a pick replaces it, Escape brings it back. */
	standIn(id: string): void;
}

/**
 * What every core hook works against, built once per render by the Page.
 * Nothing in here is state of its own: the editor state is on the node
 * (./state.ts), the refs are the Page's DOM.
 */
export type PageModel = {
	/** In the order drawn, a strip column by column: what the keyboard walks. */
	blocks: Block[];
	/** The rows they sit in. */
	layout: readonly Row[];
	arrangement: Arrangement;
	can: Can;
	editor: EditorState;
	/** Patch the editor state. Stable per Page. */
	patch: (p: EditorPatch) => void;
	/** The editor state as it is now, for a handler that just patched. */
	read: () => EditorState;
	index: PageApi["index"];
	editorOf: PageApi["editor"];
	/** The root of the Page, which takes keyboard focus while Blocks are selected. */
	rootRef: React.RefObject<HTMLDivElement | null>;
	/** Every Block's row element, by id. */
	elRefs: React.RefObject<Map<string, HTMLElement>>;
	/** Brings a Block into view, mounted or not. */
	reveal: (id: string) => void;
	/** The two input lines, for vertical travel to aim at. The summoned one
	 *  is null far more often than not, and both are without `can.append`. */
	endGhost: React.RefObject<HTMLInputElement | null>;
	summonedGhost: React.RefObject<HTMLInputElement | null>;
};
