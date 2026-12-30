// The slash menu: a command box over the Page.
//
// Opened from an input line. The Recipes for Blocks, by package
// (../../menu/rank.ts), each row an icon, a title and what it is about.
// Picking one makes a Block. Focus stays in the line's own input (moving it
// would lose the query), so this component has no keyboard of its own: it
// draws and reports clicks, and the line forwards arrow, enter and escape.
//
// The arrows step every row, folded or not, so a folded package's rows stay
// drawn, hidden; a click on a title lights its first row.

import { EmptyState, Popover, PopoverAnchor, PopoverContent } from "@softstone/ui";
import { useEffect, useRef } from "react";
import type { Recipe } from "../../core/wire";
import { docSlashList, docSlashMenu, menuItem, menuPackage } from "../../design";
import { MenuKeys, PackageEntry, RecipeEntry } from "../../menu/Entry";
import { menuPackages } from "../../menu/rank";
import type { SlashState } from "../state";

/** Gap from the line, and the least room kept to the window's edge. */
const GAP = 6;
const EDGE = 12;

export function SlashMenu({
	slash: { query, index, anchor },
	recipes,
	rows,
	onPick,
	onMove,
	onClose,
}: {
	slash: SlashState;
	/** Every Recipe for a Block. */
	recipes: Recipe[];
	/** The ones `query` leaves, as the arrows step through them. */
	rows: Recipe[];
	onPick: (recipe: Recipe) => void;
	/** Move the highlight by so many rows. */
	onMove: (delta: number) => void;
	/** A press outside both the menu and its line. */
	onClose: () => void;
}) {
	const ref = useRef<HTMLDivElement | null>(null);
	const packages = menuPackages(query, recipes, rows[index]?.id);

	// Keep the highlighted row visible while filtering narrows the list.
	useEffect(() => {
		ref.current
			?.querySelector<HTMLElement>(`[data-slash-index="${index}"]`)
			?.scrollIntoView({ block: "nearest" });
	}, [index]);

	// A softstone popover pinned to the line's input: it follows the line as the page
	// scrolls, and flips above it when the room below runs short. The caret
	// never leaves the input, so the popover takes no focus, on open or on
	// close, and a press back in the input is not a press outside.
	return (
		<Popover open onOpenChange={(open) => (open ? undefined : onClose())}>
			<PopoverAnchor virtualRef={{ current: anchor }} />
			<PopoverContent
				ref={ref}
				role="listbox"
				aria-label="Insert a block"
				side="bottom"
				align="start"
				sideOffset={GAP}
				collisionPadding={EDGE}
				className={docSlashMenu}
				onOpenAutoFocus={(e) => e.preventDefault()}
				// Escape is the line's, like every other key here: the line knows
				// whether it closes the menu or takes a stand-in back home.
				onEscapeKeyDown={(e) => e.preventDefault()}
				onCloseAutoFocus={(e) => e.preventDefault()}
				onInteractOutside={(e) => {
					if (e.target instanceof Node && anchor.contains(e.target)) e.preventDefault();
				}}
				// Every press in here would blur the line and close the menu.
				onMouseDown={(e) => e.preventDefault()}
			>
				<div className={docSlashList}>
					{rows.length === 0 ? (
						<EmptyState size="sm">
							{query.trim() ? `Nothing matches “${query.trim()}”` : "Nothing to add"}
						</EmptyState>
					) : null}
					{packages.map(({ name, titled, open, items }) => (
						<div key={name}>
							{titled ? (
								// A title, not a stop: a click lights its first row, which opens it.
								// biome-ignore lint/a11y/useKeyWithClickEvents lint/a11y/noStaticElementInteractions: the arrows reach the same rows
								<div
									data-open={open}
									onClick={() => onMove(rows.indexOf(items[0]) - index)}
									className={menuPackage}
								>
									<PackageEntry name={name} count={items.length} open={open} />
								</div>
							) : null}
							<div hidden={!open}>
								{items.map((recipe) => {
									const i = rows.indexOf(recipe);
									const lit = i === index;
									return (
										<button
											key={recipe.id}
											type="button"
											role="option"
											aria-selected={lit}
											tabIndex={-1}
											data-slash-index={i}
											data-selected={lit}
											onMouseMove={() => {
												if (!lit) onMove(i - index);
											}}
											onClick={() => onPick(recipe)}
											className={menuItem}
										>
											<RecipeEntry recipe={recipe} query={query} />
										</button>
									);
								})}
							</div>
						</div>
					))}
				</div>
				{rows.length === 0 ? null : <MenuKeys action="Insert" />}
			</PopoverContent>
		</Popover>
	);
}
