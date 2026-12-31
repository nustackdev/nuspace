// The slash menu: the menu of the Recipes for Blocks (../../menu/Menu.tsx) in a
// softstone `Popover` on the input line it was opened from. Picking one makes a
// Block.
//
// The line is its field and keeps the caret, so the popover takes no focus, on
// open or on close. It follows the line as the page scrolls, and goes above it
// where the room below runs short.

import { Popover, PopoverAnchor, PopoverContent } from "@softstone/ui";
import { useEffect, useState } from "react";
import type { Recipe } from "../../core/wire";
import { MENU_EDGE, MENU_GAP, menuHeight, menuInline, menuInlineBox } from "../../design";
import { Menu } from "../../menu/Menu";
import { menuSize } from "../../menu/rank";
import type { MenuModel } from "../../menu/useMenu";

export function SlashMenu({
	anchor,
	recipes,
	model,
	onClose,
}: {
	/** The line's input. */
	anchor: HTMLElement;
	/** Every Recipe for a Block. */
	recipes: Recipe[];
	model: MenuModel;
	/** A press outside both the menu and its line. */
	onClose: () => void;
}) {
	// Sized as it opens and as the window is resized, never while typing.
	const measure = () =>
		menuInlineBox(anchor.getBoundingClientRect(), menuHeight("inline", menuSize(recipes)));
	const [box, setBox] = useState(measure);
	// biome-ignore lint/correctness/useExhaustiveDependencies: other Recipes are another height
	useEffect(() => {
		const resize = () => setBox(measure());
		resize();
		window.addEventListener("resize", resize);
		return () => window.removeEventListener("resize", resize);
	}, [recipes, anchor]);

	return (
		<Popover open onOpenChange={(open) => (open ? undefined : onClose())}>
			<PopoverAnchor virtualRef={{ current: anchor }} />
			<PopoverContent
				role="presentation"
				side="bottom"
				align="start"
				sideOffset={MENU_GAP}
				collisionPadding={MENU_EDGE}
				className={menuInline}
				style={box}
				onOpenAutoFocus={(e) => e.preventDefault()}
				onCloseAutoFocus={(e) => e.preventDefault()}
				// Escape is the line's, like every other key here: the line knows
				// whether it closes the menu or takes a stand-in back home.
				onEscapeKeyDown={(e) => e.preventDefault()}
				// A press back in the line is not one outside.
				onInteractOutside={(e) => {
					if (e.target instanceof Node && anchor.contains(e.target)) e.preventDefault();
				}}
			>
				<Menu what="block" model={model} />
			</PopoverContent>
		</Popover>
	);
}
