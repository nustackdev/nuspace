// The slash menu's behaviour: what it lists, what a key does to it, and what
// a pick makes. The menu itself only draws (./SlashMenu.tsx); the line that
// opened it forwards the keys here. A pick inserts after the line, or on a
// stand-in (`replace`, ../state.ts) takes the place of the Block it stood for.
//
// A stand-in is only ever for a blank Block, and the Block may have been
// written meanwhile (another window, a program): so whether to replace it is
// asked again as the new one lands. Still blank, it goes; anything in it, it
// comes back as it is now. Text is never lost to a pick.
//
// The new Block is placed after the one it replaces, so that one goes out of
// sight at once (`withdraw`) and is removed only once the new one is in. An
// add that failed brings it back too.

import { useCallback, useMemo } from "react";
import type { Recipe } from "../../core/wire";
import { menuPackages, menuRows } from "../../menu/rank";
import type { PageModel } from "../api";
import type { Structure } from "../structure/useStructure";

export function useSlash(
	{ editor, patch, editorOf }: PageModel,
	recipes: Recipe[],
	{ create, withdraw }: Structure,
) {
	const { slash, ghost } = editor;
	const query = slash?.query ?? null;
	/** Every row in menu order, folded or not: what the arrows step through. */
	const rows = useMemo(
		() => (query === null ? [] : menuRows(menuPackages(query, recipes))),
		[query, recipes],
	);

	const pickSlash = useCallback(
		({ id: recipe }: Recipe) => {
			if (!slash) return;
			const old = ghost?.replace;
			// Withdrawn before the line goes, so the replaced Block never flashes back.
			const out = old && editorOf(old)?.blank() ? withdraw([old]) : null;
			patch({ slash: null, ghost: null });
			create({ after: slash.blockId }, recipe, undefined, undefined, (id) => {
				if (!out || !old) return;
				if (id && editorOf(old)?.blank() !== false) out.remove();
				else out.restore();
			});
		},
		[create, ghost, slash, editorOf, patch, withdraw],
	);

	/** Move the highlight by `d` rows, round either end. */
	const moveSlash = useCallback(
		(d: number) =>
			patch((e) => {
				if (!e.slash) return {};
				const n = Math.max(1, rows.length);
				return { slash: { ...e.slash, index: (e.slash.index + d + n) % n } };
			}),
		[patch, rows.length],
	);

	/** Returns true when the menu consumed the key. */
	const slashKey = useCallback(
		(key: string): boolean => {
			if (!slash) return false;
			if (key === "ArrowDown") moveSlash(1);
			else if (key === "ArrowUp") moveSlash(-1);
			else if (key === "Escape") patch({ slash: null });
			else if (key === "Enter") {
				const row = rows[slash.index];
				if (row) pickSlash(row);
			} else return false;
			return true;
		},
		[slash, rows, moveSlash, patch, pickSlash],
	);

	return { rows, pickSlash, slashKey, moveSlash };
}
