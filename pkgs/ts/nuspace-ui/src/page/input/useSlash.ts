// The slash menu on this Page: its state, which the editor has, and what a pick
// makes. What it lists and what a key does to it is the menu's own
// (../../menu/useMenu.ts). A pick inserts after the line, or on a stand-in
// (`replace`, ../state.ts) takes the place of the Block it stood for.
//
// A stand-in is only ever for a blank Block, and the Block may have been
// written meanwhile (another window, a program): so whether to replace it is
// asked again as the new one lands. Still blank, it goes; anything in it, it
// comes back as it is now. Text is never lost to a pick.
//
// The new Block is placed after the one it replaces, so that one goes out of
// sight at once (`withdraw`) and is removed only once the new one is in. An
// add that failed brings it back too.

import { useCallback } from "react";
import type { Recipe } from "../../core/wire";
import { type MenuModel, type MenuState, OPENED, useMenu } from "../../menu/useMenu";
import type { PageModel } from "../api";
import type { Structure } from "../structure/useStructure";

/** What it lists while it is shut: nothing is ranked then. */
const NONE: Recipe[] = [];

export function useSlash(
	{ editor, patch, editorOf }: PageModel,
	recipes: Recipe[],
	{ create, withdraw }: Structure,
): MenuModel {
	const { slash, ghost } = editor;

	const pickSlash = useCallback(
		({ id: recipe }: Recipe) => {
			if (!slash) return;
			const old = ghost?.replace;
			// Withdrawn before the line goes, so the replaced Block never flashes back.
			const out = old && editorOf(old)?.blank() ? withdraw([old]) : null;
			patch({ slash: null, ghost: null });
			create({ after: slash.after }, recipe, undefined, undefined, (id) => {
				if (!out || !old) return;
				if (id && editorOf(old)?.blank() !== false) out.remove();
				else out.restore();
			});
		},
		[create, ghost, slash, editorOf, patch, withdraw],
	);

	const set = (next: Partial<MenuState>) =>
		patch((e) => (e.slash ? { slash: { ...e.slash, ...next } } : {}));

	return useMenu(slash ? recipes : NONE, slash ?? OPENED, set, {
		onPick: pickSlash,
		onClose: () => patch({ slash: null }),
	});
}
