// The Add page popup: the Recipes of Pages, searchable, and picking one makes
// a Page of it and opens it. Over the rows, the packages (../menu/rank.ts):
// those of nuspace on top, every other package a title, open while the lit row
// is in it. cmdk's arrows step every row, folded or not, so a folded package's
// rows stay mounted, hidden; a click on a title lights its first row.
//
// A softstone `CommandPalette`, which brings the dialog, the arrows, Enter and
// Escape. Where the new Page goes is the request's (../core/addPage.ts).

import {
	CommandEmpty,
	CommandGroup,
	CommandInput,
	CommandItem,
	CommandList,
	CommandPalette,
} from "@softstone/ui";
import { useEffect, useRef, useState } from "react";
import { addPage, closeAddPage, useAddParent } from "../core/addPage";
import { useRecipes } from "../core/recipes";
import { menuItem, menuPackage } from "../design";
import { MenuKeys, PackageEntry, RecipeEntry } from "../menu/Entry";
import { menuPackages } from "../menu/rank";

export function AddPage() {
	const parent = useAddParent();
	const recipes = useRecipes("is_page");
	const [query, setQuery] = useState("");
	// cmdk's lit row, held here: its package is the open one.
	const [lit, setLit] = useState("");
	const list = useRef<HTMLDivElement | null>(null);
	// A pick sends the caret on to the new Page, so the popup does not hand it
	// back as it closes.
	const picked = useRef(false);
	const packages = menuPackages(query, recipes, lit);

	// cmdk scrolls to a row before its package unfolds: scroll again once it has.
	// biome-ignore lint/correctness/useExhaustiveDependencies: a new lit row is a new scroll
	useEffect(() => {
		list.current
			?.querySelector<HTMLElement>('[cmdk-item][data-selected="true"]')
			?.scrollIntoView({ block: "nearest" });
	}, [lit]);

	const close = () => {
		closeAddPage();
		setQuery("");
		setLit("");
	};

	const pick = (recipe: string) => {
		if (parent === null) return;
		picked.current = true;
		close();
		addPage(recipe, parent);
	};

	return (
		<CommandPalette
			open={parent !== null}
			onOpenChange={(open) => {
				if (!open) close();
			}}
			label="Add page"
			onCloseAutoFocus={(e) => {
				if (picked.current) e.preventDefault();
				picked.current = false;
			}}
			// Ranked here (../menu/rank.ts), like the `/` menu.
			shouldFilter={false}
			value={lit}
			onValueChange={setLit}
			// The arrows wrap past either end, as the `/` menu's do.
			loop
		>
			<CommandInput placeholder="Add page" value={query} onValueChange={setQuery} />
			<CommandList ref={list} className="max-h-[26rem]">
				<CommandEmpty>Nothing matches “{query.trim()}”</CommandEmpty>
				{packages.map(({ name, titled, open, items }) => (
					<div key={name}>
						{titled ? (
							// A title, not a stop: a click lights its first row, which opens it.
							// biome-ignore lint/a11y/useKeyWithClickEvents lint/a11y/noStaticElementInteractions: the arrows reach the same rows
							<div data-open={open} onClick={() => setLit(items[0].id)} className={menuPackage}>
								<PackageEntry name={name} count={items.length} open={open} />
							</div>
						) : null}
						{/* Folded rows stay mounted, hidden: cmdk's arrows step them too. */}
						<div hidden={!open}>
							<CommandGroup>
								{items.map((recipe) => (
									<CommandItem
										key={recipe.id}
										value={recipe.id}
										onSelect={() => pick(recipe.id)}
										className={menuItem}
									>
										<RecipeEntry recipe={recipe} query={query} />
									</CommandItem>
								))}
							</CommandGroup>
						</div>
					</div>
				))}
			</CommandList>
			{packages.length === 0 ? null : <MenuKeys action="Create" />}
		</CommandPalette>
	);
}
