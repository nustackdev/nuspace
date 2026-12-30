// The icons that show for a Cell or a recipe with none of its own.
//
// `icon` is a stored icon string, spelled softstone's way ("lucide:<name>",
// "emoji:<char>", "gricon:<seed>", a bare lucide name, "" for none); softstone's
// `Icon` reads and draws it. What nuspace adds is the default, derived when
// drawn and never stored: `cellIcon` for a Cell, `RECIPE_ICON` for a recipe.

import { GRICON_PREFIX } from "@softstone/ui";
import type { Look, Recipe } from "../core/wire";

/**
 * The part of an id a gricon is seeded by: after its last `_` or `-`.
 * `quiet-breeze-k3Xa9P` seeds `k3Xa9P`, `root` itself.
 */
export function seedOf(id: string): string {
	const cut = Math.max(id.lastIndexOf("_"), id.lastIndexOf("-"));
	const tail = id.slice(cut + 1);
	return tail || id;
}

/** The gricon of a Page, seeded by its id's tail. */
export function pageGricon(id: string): string {
	return `${GRICON_PREFIX}${seedOf(id)}`;
}

/** A Cell without a Spec, that only holds others. */
export const FOLDER_ICON = "lucide:folder";
/** Any other Cell. */
export const CELL_ICON = "lucide:box";

/** What a Cell with no icon of its own shows. A Block has the icon of the recipe that is called as its Spec. */
export function cellIcon({ kind, spec }: Look, id: string, recipes: readonly Recipe[]): string {
	if (kind === "page") return pageGricon(id);
	if (!spec) return FOLDER_ICON;
	const recipe = kind === "block" ? recipes.find((r) => r.id === spec) : undefined;
	return recipe?.icon || CELL_ICON;
}

/** What a recipe with no icon of its own shows: a document. */
export const RECIPE_ICON = "lucide:file-text";

/** The Recipe of an empty page. */
export const EMPTY_PAGE = "nuspace.page";

/** The `n`th gricon of the empty page's shuffle (./RecipeIcon.tsx): 64 seeds, so softstone's drawings stay cached. */
export function shuffleGricon(n: number): string {
	return `${GRICON_PREFIX}empty-${n % 64}`;
}
