// The Add page window: the menu of the Recipes for Pages (../menu/Menu.tsx) in a
// softstone `Dialog`, with a field of its own. Picking one makes a Page of it
// and opens it. Where the new Page goes is the request's (../core/addPage.ts).

import { Dialog, DialogContent, DialogTitle } from "@softstone/ui";
import { Search } from "lucide-react";
import { useRef, useState } from "react";
import { addPage, closeAddPage, useAddParent } from "../core/addPage";
import { useRecipes } from "../core/recipes";
import type { Recipe } from "../core/wire";
import { menuField, menuHeight, menuInput, menuWindow } from "../design";
import { Menu } from "../menu/Menu";
import { menuSize } from "../menu/rank";
import { OPENED, useMenu } from "../menu/useMenu";

export function AddPage() {
	const parent = useAddParent();
	const recipes = useRecipes("is_page");
	// A pick sends the caret on to the new Page, so the window does not hand it
	// back as it closes.
	const picked = useRef(false);

	const pick = ({ id }: Recipe) => {
		if (parent === null) return;
		picked.current = true;
		closeAddPage();
		addPage(id, parent);
	};

	return (
		<Dialog
			open={parent !== null}
			onOpenChange={(open) => {
				if (!open) closeAddPage();
			}}
		>
			<DialogContent
				className={menuWindow}
				style={{ height: menuHeight("window", menuSize(recipes)) }}
				showClose={false}
				aria-describedby={undefined}
				onCloseAutoFocus={(e) => {
					if (picked.current) e.preventDefault();
					picked.current = false;
				}}
			>
				<DialogTitle className="sr-only">Add page</DialogTitle>
				<Searched recipes={recipes} onPick={pick} />
			</DialogContent>
		</Dialog>
	);
}

/** The field and its menu. Mounted as the window opens, so each time it starts anew. */
function Searched({ recipes, onPick }: { recipes: Recipe[]; onPick: (recipe: Recipe) => void }) {
	const [state, setState] = useState(OPENED);
	const model = useMenu(recipes, state, (next) => setState((s) => ({ ...s, ...next })), {
		onPick,
		onClose: closeAddPage,
	});
	return (
		<>
			<div className={menuField}>
				<Search aria-hidden="true" />
				<input
					{...model.field}
					aria-label="Add page"
					placeholder="Add page"
					className={menuInput}
					value={model.query}
					onChange={(e) => model.type(e.currentTarget.value)}
					onKeyDown={model.onKey}
				/>
			</div>
			<Menu what="page" model={model} />
		</>
	);
}
