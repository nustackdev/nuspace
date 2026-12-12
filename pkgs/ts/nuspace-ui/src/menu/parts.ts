// One menu, two triggers. A `...` opens a kit dropdown and a right-click opens
// a kit context menu, and the two must hold the same items, so a menu's items
// are written once against these parts and rendered with whichever set its
// trigger needs. The kit's two families take the same props, so swapping the
// set is all it takes.
//
// Down here with the menus, not in the shell: the sidebar and a pane both
// draw menus, and neither may import the frame it sits in.

import {
	ContextMenuItem,
	ContextMenuLabel,
	ContextMenuSeparator,
	ContextMenuShortcut,
	DropdownMenuItem,
	DropdownMenuLabel,
	DropdownMenuSeparator,
	DropdownMenuShortcut,
} from "@nustackdev/ui-kit";
import type * as React from "react";
import { createElement } from "react";

type ItemProps = {
	onSelect?: (e: Event) => void;
	variant?: "default" | "danger";
	disabled?: boolean;
	className?: string;
	role?: string;
	"aria-checked"?: boolean;
	children?: React.ReactNode;
};

export type MenuParts = {
	Item: React.ComponentType<ItemProps>;
	Separator: React.ComponentType;
	/** An item's shortcut, on its right: keys by name, or a word. */
	Shortcut: React.ComponentType<{ keys?: readonly string[]; children?: React.ReactNode }>;
	/** A line that names, not an item: a group's heading. */
	Label: React.ComponentType<{ className?: string; children?: React.ReactNode }>;
};

export const dropdownParts: MenuParts = {
	Item: DropdownMenuItem,
	Separator: DropdownMenuSeparator,
	Shortcut: DropdownMenuShortcut,
	Label: DropdownMenuLabel,
};

export const contextParts: MenuParts = {
	Item: ContextMenuItem,
	Separator: ContextMenuSeparator,
	Shortcut: ContextMenuShortcut,
	Label: ContextMenuLabel,
};

/**
 * `parts` without key hints, for the phone: it has no keys. A word in the
 * shortcut's place (Copy, Copied) stays.
 */
function withoutKeys(parts: MenuParts): MenuParts {
	const { Shortcut } = parts;
	return {
		...parts,
		Shortcut: ({ keys, children }) => (keys ? null : createElement(Shortcut, null, children)),
	};
}

/** The phone's dropdown parts: the kit draws them in a bottom sheet, no key hints. */
export const dropdownTouchParts: MenuParts = withoutKeys(dropdownParts);

/** The phone's context menu parts, for a long-press: no key hints. */
export const contextTouchParts: MenuParts = withoutKeys(contextParts);
