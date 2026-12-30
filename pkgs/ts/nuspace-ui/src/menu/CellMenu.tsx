// The menu of a Cell, the same wherever the Cell is: a row of the sidebar
// (../sidebar/CellsTree.tsx) and the header over it (../viewer/ViewerHeader.tsx),
// each off its `...` and a right-click.
//
//   Open in full          only of one on the desk that shows
//   Open to the side      only of one that doesn't show
//   Open in a new desk    not of one on the desk that shows
//   Copy link             its permalink, which survives renames and moves, with
//                         the params it shows with
//   Add page inside       only of a Page
//   Restart               only of a Page that is open: no other one runs here

import {
	ContextMenu,
	ContextMenuContent,
	ContextMenuItem,
	ContextMenuSeparator,
	ContextMenuShortcut,
	ContextMenuTrigger,
	DropdownMenuContent,
	DropdownMenuItem,
	DropdownMenuSeparator,
	DropdownMenuShortcut,
} from "@nustackdev/ui-kit";
import { Columns3, Link, Maximize2, PanelRight, Plus, RotateCcw } from "lucide-react";
import type * as React from "react";
import { NEW_INSIDE_KEYS, openAddPage } from "../core/addPage";
import { copyWithToast } from "../core/clipboard";
import { openInFull, openInNewDesk, whereIs } from "../core/open";
import { isOpenPage } from "../core/place";
import { paramsOf } from "../core/router";
import { cellHref, emitPages } from "../core/wire";
import { cellMenu } from "../design";
import { openToTheSide } from "../desk/open";

// A `...` opens a kit dropdown and a right-click a kit context menu. The two
// take the same props, so the items are written once.
const DROPDOWN = {
	Item: DropdownMenuItem,
	Separator: DropdownMenuSeparator,
	Shortcut: DropdownMenuShortcut,
};
const CONTEXT = {
	Item: ContextMenuItem,
	Separator: ContextMenuSeparator,
	Shortcut: ContextMenuShortcut,
};

/** What a menu is of. */
export type MenuOf = {
	cell: string;
	/** Whether it is a Page. */
	page: boolean;
};

/** Mounted as its menu opens, so what is open is read then. */
function Items({ cell, page, parts }: MenuOf & { parts: typeof DROPDOWN | typeof CONTEXT }) {
	const { Item, Separator, Shortcut } = parts;
	const where = whereIs(cell).kind;
	const bare = { cell, params: {} };
	const link = () => window.location.origin + cellHref(cell, paramsOf(cell));
	return (
		<>
			{where === "desk" ? (
				<Item onSelect={() => openInFull(bare)}>
					<Maximize2 />
					Open in full
				</Item>
			) : null}
			{where === "none" ? (
				<Item onSelect={() => openToTheSide(bare)}>
					<PanelRight />
					Open to the side
				</Item>
			) : null}
			{where !== "desk" ? (
				<Item onSelect={() => openInNewDesk(bare)}>
					<Columns3 />
					Open in a new desk
				</Item>
			) : null}
			<Separator />
			<Item onSelect={() => void copyWithToast(link())}>
				<Link />
				Copy link
			</Item>
			{page ? (
				<Item onSelect={() => openAddPage(cell)}>
					<Plus />
					Add page inside
					<Shortcut keys={NEW_INSIDE_KEYS} />
				</Item>
			) : null}
			{isOpenPage(cell) ? (
				<Item onSelect={() => emitPages("page.restart", { page: cell })}>
					<RotateCcw />
					Restart
				</Item>
			) : null}
		</>
	);
}

/** What a kit `DropdownMenu` holds for a Cell, beside its trigger. */
export function CellDropdownContent({ align, ...of }: MenuOf & { align: "start" | "end" }) {
	return (
		<DropdownMenuContent align={align} className={cellMenu}>
			<Items {...of} parts={DROPDOWN} />
		</DropdownMenuContent>
	);
}

/** The menu on a right-click anywhere on `children`, one element. */
export function CellContextMenu({ children, ...of }: MenuOf & { children: React.ReactNode }) {
	return (
		<ContextMenu>
			<ContextMenuTrigger asChild>{children}</ContextMenuTrigger>
			<ContextMenuContent className={cellMenu}>
				<Items {...of} parts={CONTEXT} />
			</ContextMenuContent>
		</ContextMenu>
	);
}
