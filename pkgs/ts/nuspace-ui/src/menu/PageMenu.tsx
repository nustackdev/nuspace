// The menu of a Page, the same wherever the Page is: a row of the sidebar
// (../sidebar/CellsTree.tsx) and the header over it (../viewer/ViewerHeader.tsx),
// each off its `...` and a right-click.
//
//   Copy link         its permalink, which survives renames and moves, with
//                     its params when it is open
//   Add page inside
//   Restart           only of the Page that is open: no other one runs here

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
import { soloPage } from "../core/solo";
import { cellHref, emitPages } from "../core/wire";
import { pageMenu } from "../design";

// A `...` opens a kit dropdown and a right-click a kit context menu. The two
// take the same props, so the items are written once.
const DROPDOWN = { Item: DropdownMenuItem, Shortcut: DropdownMenuShortcut };
const CONTEXT = { Item: ContextMenuItem, Shortcut: ContextMenuShortcut };

/** Mounted as its menu opens, so what is open is read then. */
function Items({ page, parts }: { page: string; parts: typeof DROPDOWN | typeof CONTEXT }) {
	const { Item, Shortcut } = parts;
	const open = soloPage() === page;
	const link = () => {
		const { origin, search } = window.location;
		return `${origin}${cellHref(page)}${open ? search : ""}`;
	};
	return (
		<>
			<Item onSelect={() => void copyWithToast(link())}>
				<Link />
				Copy link
			</Item>
			<Item onSelect={() => openAddPage(page)}>
				<Plus />
				Add page inside
				<Shortcut keys={NEW_INSIDE_KEYS} />
			</Item>
			{open ? (
				<Item onSelect={() => emitPages("page.restart", { page })}>
					<RotateCcw />
					Restart
				</Item>
			) : null}
		</>
	);
}

/** What a kit `DropdownMenu` holds for a Page, beside its trigger. */
export function PageDropdownContent({ page, align }: { page: string; align: "start" | "end" }) {
	return (
		<DropdownMenuContent align={align} className={pageMenu}>
			<Items page={page} parts={DROPDOWN} />
		</DropdownMenuContent>
	);
}

/** The menu on a right-click anywhere on `children`, one element. */
export function PageContextMenu({ page, children }: { page: string; children: React.ReactNode }) {
	return (
		<ContextMenu>
			<ContextMenuTrigger asChild>{children}</ContextMenuTrigger>
			<ContextMenuContent className={pageMenu}>
				<Items page={page} parts={CONTEXT} />
			</ContextMenuContent>
		</ContextMenu>
	);
}
