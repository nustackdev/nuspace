// What the keyboard shortcuts sheet lists. Whether it is open, and the key
// that opens it, are ../core/keys.ts.
//
// Written by hand, next to the handlers it describes: most of what a reader
// needs, where the focus has to be and what the key does there, is not in the
// code. Change a binding and change its line here.

import { NEW_INSIDE_KEYS, NEW_PAGE_KEYS } from "../core/addPage";
import { KEYS_KEYS } from "../core/keys";
import { SIDEBAR_KEYS } from "../sidebar/collapse";

/** One line: what it does, and its keys. More than one entry in `keys` is "either of these". */
type Binding = { does: string; keys: readonly (readonly string[])[] };

/** A group of lines, under where the focus has to be for them to work. */
type BindingGroup = { title: string; bindings: Binding[] };

export const BINDINGS: BindingGroup[] = [
	{
		title: "Anywhere",
		bindings: [
			{ does: "New page", keys: [NEW_PAGE_KEYS] },
			{ does: "New page in this one", keys: [NEW_INSIDE_KEYS] },
			{ does: "Show or hide the sidebar", keys: [SIDEBAR_KEYS] },
			{ does: "Keyboard shortcuts", keys: [KEYS_KEYS] },
		],
	},
	{
		title: "Sidebar",
		bindings: [
			{ does: "Move up and down", keys: [["up"], ["down"]] },
			{ does: "Unfold, or step in", keys: [["right"]] },
			{ does: "Fold, or step out", keys: [["left"]] },
			{ does: "Open", keys: [["enter"], ["space"]] },
			{ does: "Open in a browser tab", keys: [["mod", "Click"]] },
		],
	},
	{
		title: "Writing",
		bindings: [
			{ does: "New block below", keys: [["mod", "enter"]] },
			{ does: "Delete an empty block", keys: [["backspace"]] },
			{ does: "Insert a block, on a new line", keys: [["/"]] },
		],
	},
	{
		title: "Selected blocks",
		bindings: [
			{
				does: "Move up and down the page",
				keys: [
					["mod", "up"],
					["mod", "down"],
				],
			},
			{ does: "Copy", keys: [["mod", "C"]] },
			{ does: "Delete", keys: [["backspace"]] },
			{ does: "Clear the selection", keys: [["esc"]] },
		],
	},
];
