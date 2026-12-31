// The Recipes section, under the tree: the Recipes for Pages, by the package
// they ship in, in the order they came in. A click on one makes a Page of it at
// the top and opens it, as picking it in the Add page popup does. What it is
// about shows off the sidebar's right edge.
//
// A package is folded until it is opened, and what is open is of this browser.
// It leads nowhere, so its whole row folds it, and so do the arrows.

import { Icon } from "@softstone/ui";
import { ChevronRight, Package } from "lucide-react";
import { useCallback, useState } from "react";
import { newPage } from "../core/addPage";
import { readStored, writeStored } from "../core/stored";
import type { Recipe } from "../core/wire";
import { sidebarIcon, sidebarLaneChevron } from "../design";
import { RECIPE_ICON } from "../icon/defaults";
import { packageOf } from "../menu/rank";
import { useSidebarNav } from "./focus";
import { SidebarRow } from "./SidebarRow";

/** A row of the section: a package, or one of its Recipes while it is open. */
export type RecipeRow = { key: string; name: string; open: boolean; recipe?: Recipe };

/** The key of a package's row, which no Cell has as its id. */
const packageKey = (name: string) => `recipes:${name}`;

/** The rows of the section, top to bottom, given which packages are open. */
export function recipeRows(recipes: Recipe[], opened: readonly string[]): RecipeRow[] {
	const names = [...new Set(recipes.map((r) => packageOf(r.id)))];
	return names.flatMap((name) => {
		const open = opened.includes(name);
		const inside = open ? recipes.filter((r) => packageOf(r.id) === name) : [];
		return [
			{ key: packageKey(name), name, open },
			...inside.map((recipe) => ({ key: `recipes:${recipe.id}`, name, open, recipe })),
		];
	});
}

const OPENED_KEY = "nuspace.sidebar.recipes.opened";

/** The packages that are open, kept across reloads, and how to open or fold one. */
export function useOpenedPackages(): [string[], (name: string, open: boolean) => void] {
	const [opened, setOpened] = useState(() =>
		(readStored(OPENED_KEY) ?? "").split(" ").filter(Boolean),
	);
	const set = useCallback(
		(name: string, open: boolean) => {
			const others = opened.filter((n) => n !== name);
			const next = open ? [...others, name] : others;
			setOpened(next);
			writeStored(OPENED_KEY, next.join(" "));
		},
		[opened],
	);
	return [opened, set];
}

export function Recipes({
	rows,
	onOpen,
}: {
	rows: RecipeRow[];
	onOpen: (name: string, open: boolean) => void;
}) {
	const { focusKey } = useSidebarNav();
	return rows.map(({ key, name, open, recipe }) =>
		recipe ? (
			<SidebarRow
				key={key}
				rowKey={key}
				label={recipe.title}
				depth={1}
				tip={recipe.about}
				icon={<Icon icon={recipe.icon} fallback={RECIPE_ICON} className={sidebarIcon(false)} />}
				onClick={() => newPage(recipe.id)}
				onKeyDown={(e) => {
					if (e.key !== "ArrowLeft") return;
					e.preventDefault();
					focusKey(packageKey(name));
				}}
			/>
		) : (
			<SidebarRow
				key={key}
				rowKey={key}
				label={name}
				depth={0}
				open={open}
				icon={
					<>
						<Package aria-hidden="true" className={sidebarIcon(true)} />
						<ChevronRight aria-hidden="true" className={sidebarLaneChevron(open)} />
					</>
				}
				onClick={() => onOpen(name, !open)}
				onKeyDown={(e) => {
					if (e.key !== (open ? "ArrowLeft" : "ArrowRight")) return;
					e.preventDefault();
					onOpen(name, !open);
				}}
			/>
		),
	);
}
