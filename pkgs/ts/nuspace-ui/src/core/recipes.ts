// The Recipes a menu offers, off the `menu` node (./wire.ts).

import { useListProp } from "@nustackdev/nu-ui";
import { useMemo } from "react";
import { MENU, type Recipe } from "./wire";

/** The Recipes for Pages or for Blocks, by their tag, in the order to show. */
export function useRecipes(tag: "page" | "block"): Recipe[] {
	const recipes = useListProp<Recipe>(MENU, "recipes");
	return useMemo(() => recipes.filter((r) => r.tags.includes(tag)), [recipes, tag]);
}
