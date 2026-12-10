// A pane's plane menu, as its header opens it: a kit dropdown off a trigger
// (the `...`, or the plane's own crumb) and a kit context menu off a
// right-click anywhere on the header (./PaneHeader.tsx). Both hold the one
// plane menu (../menu/PlaneMenuItems.tsx), built by the pane for where it
// sits (./Pane.tsx), so every way in opens the same groups:
//
//   plane info, run info, links, open, place, plane, run, view, delete
//
// What each group holds and where a row shows is the list's. A dropdown
// renders it with the dropdown's parts, a right-click with the context
// menu's (../menu/parts.ts).

import {
	ContextMenu,
	ContextMenuContent,
	ContextMenuTrigger,
	DropdownMenu,
	DropdownMenuContent,
	DropdownMenuTrigger,
} from "@nustackdev/ui-kit";
import type * as React from "react";
import { planeMenu } from "../design";
import { PlaneMenuItems, type PlaneMenuProps } from "../menu/PlaneMenuItems";
import { contextParts, dropdownParts } from "../menu/parts";

/** The `...`'s name on a pane's header. */
export const PLANE_MENU = "Plane menu";

/** The plane menu as a dropdown off `children`, its trigger. */
export function PlaneDropdown({
	menu,
	align = "end",
	open,
	onOpenChange,
	children,
}: {
	menu: PlaneMenuProps;
	align?: "start" | "end";
	/** Controlled open state; the menu keeps its own when left out. */
	open?: boolean;
	onOpenChange?: (open: boolean) => void;
	/** The trigger, one element. */
	children: React.ReactNode;
}) {
	return (
		<DropdownMenu open={open} onOpenChange={onOpenChange}>
			<DropdownMenuTrigger asChild>{children}</DropdownMenuTrigger>
			<DropdownMenuContent align={align} className={planeMenu}>
				<PlaneMenuItems parts={dropdownParts} {...menu} />
			</DropdownMenuContent>
		</DropdownMenu>
	);
}

/** The plane menu on a right-click anywhere on `children`, one element. */
export function PlaneContextMenu({
	menu,
	children,
}: {
	menu: PlaneMenuProps;
	children: React.ReactNode;
}) {
	return (
		<ContextMenu>
			<ContextMenuTrigger asChild>{children}</ContextMenuTrigger>
			<ContextMenuContent className={planeMenu}>
				<PlaneMenuItems parts={contextParts} {...menu} />
			</ContextMenuContent>
		</ContextMenu>
	);
}
