// Where a new Page goes, and the keys that ask for one.
//
// The header's `+`, the New page row, a row's `+`, the menu of a Cell and the
// empty stage all open one popup (../sidebar/AddPage.tsx), and so do the
// keys, from anywhere. So the request is a store of its own, not a prop, and in
// core, so that none of them imports another's folder for it.

import { History } from "@nustackdev/nu-ui";
import { isMac } from "@softstone/ui";
import { useEffect, useSyncExternalStore } from "react";
import { added, awaitAdded, refused } from "./answers";
import { isMissing } from "./place";
import { focusedCell } from "./router";
import { cellHref, emitSidebar, PAGE_ADDED, REFUSED, ROOT, register, TYPES } from "./wire";

register(TYPES.sidebar, { handlers: { [PAGE_ADDED]: added, [REFUSED]: refused } });

/** The Cell the new one goes in, or `ROOT`. Null while the popup is shut. */
let parent: string | null = null;
/** What to do with the new one once it is there. */
let then: (page: string) => void = show;
const subscribers = new Set<() => void>();

function subscribe(cb: () => void): () => void {
	subscribers.add(cb);
	return () => subscribers.delete(cb);
}

function show(page: string): void {
	History.push(cellHref(page));
}

function set(next: string | null): void {
	if (next === parent) return;
	parent = next;
	for (const cb of subscribers) cb();
}

/** Open the popup for a Page in `parent`, at the top when left out. The new one opens, or `done` gets it. */
export function openAddPage(parent: string = ROOT, done: (page: string) => void = show): void {
	then = done;
	set(parent);
}

/** Close it without making anything. */
export function closeAddPage(): void {
	set(null);
}

/** Where the Page asked for goes, null while the popup is shut. */
export function useAddParent(): string | null {
	return useSyncExternalStore(
		subscribe,
		() => parent,
		() => parent,
	);
}

/** Make a Page of `recipe` in `parent`, as the popup was opened for. */
export function addPage(recipe: string, parent: string): void {
	const done = then;
	const token = awaitAdded((page) => {
		if (page) done(page);
	});
	emitSidebar("page.add", { token, recipe, parent });
}

/** Make a Page of `recipe` at the top and open it, with no popup. */
export function newPage(recipe: string): void {
	then = show;
	addPage(recipe, ROOT);
}

/** A new Page at the top, by key name; the softstone `Shortcut` spells it. */
export const NEW_PAGE_KEYS = ["mod", "alt", "N"] as const;

/** The same with shift: a new Page inside the one you are on. */
export const NEW_INSIDE_KEYS = ["mod", "alt", "shift", "N"] as const;

/** What the row of a Cell in the tree carries: its id, for what acts on the Cell you are on or point at. */
export const CELL_ATTR = "data-row-cell";

/** The Cell you are on: of the row that holds the keyboard, else of what shows. */
function currentCell(): string {
	const row = document.activeElement?.closest(`[${CELL_ATTR}]`);
	const shown = focusedCell();
	return row?.getAttribute(CELL_ATTR) || (isMissing(shown) ? ROOT : shown || ROOT);
}

/**
 * Cmd/ctrl+alt+N opens the popup for a Page at the top, with shift for one
 * inside the Cell you are on. Read off `code`, not `key`: Option+N on a Mac
 * types a dead key, not an N. Off a Mac, not with AltGr held, where ctrl+alt
 * is how a layout types a letter. On a Mac there is no AltGr, and Firefox
 * reports Option as one. Mount it once.
 */
export function useNewPageShortcut(): void {
	useEffect(() => {
		const onKey = (e: KeyboardEvent) => {
			if (e.code !== "KeyN" || !(e.metaKey || e.ctrlKey) || !e.altKey) return;
			if (!isMac() && e.getModifierState("AltGraph")) return;
			e.preventDefault();
			openAddPage(e.shiftKey ? currentCell() : ROOT);
		};
		// Capture: an editor stops the keys it answers, and this one has to
		// work from inside it too.
		window.addEventListener("keydown", onKey, true);
		return () => window.removeEventListener("keydown", onKey, true);
	}, []);
}
