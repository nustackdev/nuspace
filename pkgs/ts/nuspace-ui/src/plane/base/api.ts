// The plane's one surface: what a sugar set acts through, and what the slot
// holds.
//
// The plane core is kind-blind. It knows cells in order, the classes each
// one keeps, and the interaction state it owns in `local` (./state.ts):
// selection, focus requests, the input lines, the menu. Everything a layer
// above it may do to a plane is here and nowhere else, so a sugar never
// reaches past it into the core's hooks, and the core never learns what a
// sugar does with it.
//
// Every write to structure goes to its owner (./writes.ts), a create with a
// token the server answers with the id it minted, so the caret aims at a
// known cell rather than one guessed from a position.
// Focus and selection are local state only: a focus request parks until the
// cell can take it (../cells/focus/useFocusRouting.ts).
//
// `PlaneHandle` is the other direction: what the slot above hands down into
// the plane, one object instead of a ref per gesture. The title reports its
// intents through it, and a press anywhere in the slot can start a box
// selection over the cells.
//
// `PlaneModel` is what the core's own hooks share. Not part of the surface:
// sugar never sees it.

import type { FocusAt, MarkdownHandle } from "@nustackdev/ui-kit";
import type * as React from "react";
import type { TitleIntent } from "./intents";
import type { Can } from "./ref";
import type { EditorPatch, EditorState } from "./state";
import type { Cell, LayoutRow } from "./types";
import type { PlaneWrites } from "./writes";

/** Where a new cell goes: after that cell, at the top when null. */
export type Place = { after: string | null };

/**
 * Where the caret goes. A cell's markdown editor (or its open source) at an edge,
 * under a screen x on its first or last line, or where its own caret already
 * is ("kept"); or the title above the plane.
 */
export type FocusTarget = { cell: string; at: FocusAt } | { title: "start" | "end" };

/**
 * What the caret meets leaving a cell one way, as the plane is now. Kind
 * blind: which classes the cell there keeps is the asker's to look up.
 */
export type Beside = {
	/** The next cell that way, past any being deleted. Null when there is none. */
	cell: string | null;
	/** An input line sits in between: the summoned one, or the end line under the last cell. */
	line: boolean;
	/** Up from the top cell, with nothing in between: the title, where the host has one. */
	title: boolean;
};

/** A focus request for a cell being created, and what it carries. */
export type FocusRequest = {
	at: FocusAt;
	/** Typed in once the editor has the caret, as the person's own keys. */
	text?: string;
	/** Appended to the document before it is focused. */
	markdown?: string;
	/** Hears the request consumed, with the handle that took it. */
	landed?: (doc: MarkdownHandle) => void;
};

/** Cells out of sight, waiting on their delete (`PlaneApi.withdraw`). */
export type Withdrawal = { remove(): void; restore(): void };

export interface PlaneApi {
	// -- read
	/** What the plane's switches offer: a rule checks the ones its action needs. */
	readonly can: Can;
	/** The cells in order, each with the classes it keeps. Live as of this call's render. */
	readonly cells: readonly { id: string; classes: readonly string[] }[];
	/** A cell's position, -1 when it is not there. */
	index(id: string): number;
	/** The cell's markdown editor's handle, from the kit. Null while it takes no commands. */
	editor(id: string): MarkdownHandle | null;
	/** The installed spec that is `cls`'s default, null when none is. */
	defaultSpec(cls: string): string | null;
	/** What is next to cell `id` that way: a cell, an input line, the title. */
	beside(id: string, dir: "up" | "down"): Beside;

	// -- structure: every write is an op
	/**
	 * A cell made from `spec` at `at`; the server mints its id. With `focus`,
	 * the request (and what it carries) waits for its markdown editor; without, a
	 * cell from a spec is landed on selected, an empty program opens its source.
	 */
	create(at: Place, spec: string, focus?: FocusRequest): void;
	/**
	 * The one delete path. The cells go (hidden until the server drops them)
	 * and the caret goes to `focus`. Left out, the cell above the first one
	 * is selected; null leaves focus and selection where they are.
	 */
	remove(ids: string[], focus?: FocusTarget | null): void;
	/**
	 * `remove` in two steps, for a delete that must wait on something else
	 * landing first. The cells go out of sight now, focus and selection left
	 * where they are; then `remove` sends the delete, or `restore` brings them
	 * back as they were. Either, once.
	 */
	withdraw(ids: string[]): Withdrawal;

	// -- focus and selection: local state only
	/** A focus request, taken up when the cell is ready. */
	focus(target: FocusTarget): void;
	/** Cell selection: these cells, extended from `anchor` (the first by default). */
	select(ids: string[], anchor?: string): void;

	// -- input line and menu
	/** An input line after `after` (null: the top), the caret in it. Escape goes to `home`. */
	openInput(after: string | null, home?: FocusTarget): void;
	/** The menu in that cell's place: a pick replaces it, Escape brings it back. */
	standIn(id: string): void;
}

/** What the slot holds of the plane under it. */
export interface PlaneHandle {
	/** The plane's name reports an intent (Enter in the slot header's name field). True when the plane acted on it. */
	title(intent: TitleIntent): boolean;
	/** A press landed in the slot: where a box selection over the cells starts. */
	press(e: React.PointerEvent): void;
}

/**
 * What every core hook works against, built once per render by the plane.
 * Nothing in here is state of its own: the editor state is the store's
 * (./state.ts), the refs are the plane's DOM.
 */
export type PlaneModel = {
	planeId: string;
	/** In the layout's reading order (../arrangement/layout/model.ts): what the keyboard walks. */
	cells: Cell[];
	/** How the cells are drawn. */
	layout: LayoutRow[];
	/** What the plane's switches offer (./ref.ts `canOf`). */
	can: Can;
	editor: EditorState;
	/** Patch this slot's editor state. Stable per plane. */
	patch: (p: EditorPatch) => void;
	/** This slot's editor state as it is now, for a handler that just patched. */
	read: () => EditorState;
	/** Where its writes go: SpaceRef, or the PlaneRef's own events (./writes.ts). */
	writes: PlaneWrites;
	/** A cell's position in `cells`, -1 when it is not there. */
	index: (id: string) => number;
	/** The cell's markdown editor's handle, from the kit (`PlaneApi.editor`). */
	editorOf: (id: string) => MarkdownHandle | null;
	/** The plane root, which takes keyboard focus in cell-selection mode. */
	rootRef: React.RefObject<HTMLDivElement | null>;
	/** Every cell's row element, by id, for scrolling and drop targeting. */
	elRefs: React.RefObject<Map<string, HTMLElement>>;
	/** The two input lines, for vertical travel to aim at. `plusGhost` is
	 *  the summoned one, and is null far more often than not. */
	endGhost: React.RefObject<HTMLInputElement | null>;
	plusGhost: React.RefObject<HTMLInputElement | null>;
};
