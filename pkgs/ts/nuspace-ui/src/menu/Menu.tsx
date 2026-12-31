// A menu of Recipes, everything but its container and its field: the groups, the
// list, the right side, the keys. `/` (../page/input/SlashMenu.tsx) and the Add
// page window (../sidebar/AddPage.tsx) put the same one in a popover and in a
// dialog.
//
// The caret stays in the field: nothing here takes the focus, and a press does
// not take it from there either.

import { EmptyState } from "@softstone/ui";
import { useState } from "react";
import { menuFootAbout, menuNoRows, menuPanel, menuSides } from "../design";
import { MenuDetails } from "./MenuDetails";
import { MenuGroups } from "./MenuGroups";
import { MenuKey, MenuKeys } from "./MenuKeys";
import { MenuList } from "./MenuList";
import type { MenuModel } from "./useMenu";

export function Menu({ what, model }: { what: "page" | "block"; model: MenuModel }) {
	const { query, group, groups, rows, index } = model;
	const recipe = rows[index];
	/** Whether the right side has more than it shows. */
	const [cut, setCut] = useState(false);
	return (
		// biome-ignore lint/a11y/noStaticElementInteractions: it only keeps the caret in the field
		<div className={menuPanel} onMouseDown={(e) => e.preventDefault()}>
			{groups.length ? <MenuGroups model={model} /> : null}
			{recipe ? (
				<div className={menuSides}>
					<MenuList what={what} model={model} />
					<MenuDetails key={recipe.id} recipe={recipe} model={model} onCut={setCut} />
				</div>
			) : (
				<div className={menuNoRows}>
					<EmptyState size="sm">
						{query.trim() ? `Nothing matches “${query.trim()}”` : "Nothing to add"}
					</EmptyState>
				</div>
			)}
			<MenuKeys
				action="Add"
				group={groups.length > 0}
				more={recipe && cut ? <MenuKey keys={["shift+down"]}>Scroll</MenuKey> : null}
			/>
			{recipe ? (
				<div className={menuFootAbout}>
					<p className="line-clamp-2 min-h-[2lh]">{recipe.about}</p>
				</div>
			) : null}
			<div role="status" className="sr-only">
				{`${rows.length} ${what}${rows.length === 1 ? "" : "s"}${group ? `, ${group}` : ""}`}
			</div>
		</div>
	);
}
