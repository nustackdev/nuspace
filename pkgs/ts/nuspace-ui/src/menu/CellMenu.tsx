// The menu of a Cell, the same wherever the Cell is: a row of the sidebar
// (../sidebar/CellsTree.tsx) and the header over it (../viewer/ViewerHeader.tsx),
// each off its `...` and a right-click.
//
//   Copy link         its permalink, which survives renames and moves, with
//                     the params it shows with
//   Add page inside   only in a Page
//   Restart           only of a Page that is open: no other one runs here

import {
	ContextMenu,
	ContextMenuContent,
	ContextMenuItem,
	ContextMenuShortcut,
	ContextMenuTrigger,
	DropdownMenuContent,
	DropdownMenuItem,
	DropdownMenuShortcut,
} from "@nustackdev/ui-kit";
import { Link, Plus, RotateCcw } from "lucide-react";
import type * as React from "react";
import { NEW_INSIDE_KEYS, openAddPage } from "../core/addPage";
import { copyWithToast } from "../core/clipboard";
import { isOpenPage } from "../core/place";
import { paramsOf } from "../core/router";
import { cellHref, emitPages } from "../core/wire";
import { cellMenu } from "../design";

/** What a menu is of. */
export type MenuOf = {
	cell: string;
	/** Whether it is a Page. */
	page: boolean;
};

// A `...` opens a kit dropdown and a right-click a kit context menu. The two
// take the same props, so the items are written once.
const DROPDOWN = { Item: DropdownMenuItem, Shortcut: DropdownMenuShortcut };
const CONTEXT = { Item: ContextMenuItem, Shortcut: ContextMenuShortcut };

/** Mounted as its menu opens, so what is open is read then. */
function Items({ cell, page, parts }: MenuOf & { parts: typeof DROPDOWN | typeof CONTEXT }) {
	const { Item, Shortcut } = parts;
	const link = () => window.location.origin + cellHref(cell, paramsOf(cell));
	return (
		<>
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
