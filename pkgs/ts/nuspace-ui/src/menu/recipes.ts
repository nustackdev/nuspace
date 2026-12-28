// The Recipes a menu offers, off the `menu` node (../core/wire.ts).

import { useListProp } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { MENU, type Recipe } from "../core/wire";

/** The Recipes of `+` (`page`) or `/` (`block`), in the order to show. */
export function useRecipes(menu: Recipe["menu"]): Recipe[] {
	const recipes = useListProp<Recipe>(MENU, "recipes");
	return useMemo(() => recipes.filter((r) => r.menu === menu), [recipes, menu]);
}
