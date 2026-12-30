// The menu of a Cell, the same wherever the Cell is: a row of the sidebar
// (../sidebar/CellsTree.tsx), the header over it (../viewer/ViewerHeader.tsx)
// and its window in the tray (../tray/TrayLayer.tsx), each off its `...` and a
// right-click. It leaves out where the Cell is already.
//
//   Open                  by itself on the stage, "in full" of one that shows
//                         elsewhere
//   Open to the side      not of one that the stage shows
//   Open in a new desk    not of one on the desk that shows
//   Open in tray          not on a touch device, which has none
//   Copy link             its permalink, which survives renames and moves, with
//                         the params it shows with
//   Add page inside       only of a Page. Off a row the new one opens in full, off a
//                         Viewer in its place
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
	useTouch,
} from "@nustackdev/ui-kit";
import {
	Columns3,
	Link,
	Maximize2,
	PanelRight,
	PictureInPicture2,
	Plus,
	RotateCcw,
} from "lucide-react";
import type * as React from "react";
import { NEW_INSIDE_KEYS, openAddPage } from "../core/addPage";
import { copyWithToast } from "../core/clipboard";
import {
	follow,
	openInFull,
	openInNewDesk,
	openInTray,
	staysOnStage,
	whereIs,
	withParams,
} from "../core/open";
import { isOpenPage } from "../core/place";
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
	/** Whether it is the menu of a Viewer, which then shows what is made from it, as it does a link. */
	inViewer?: boolean;
};

/** What a drop on the bar of the tray says too. */
export const OPEN_IN_TRAY = "Open in tray";

/** Mounted as its menu opens, so what is open and where is read then. */
function Items({
	cell,
	page,
	inViewer,
	parts,
}: MenuOf & { parts: typeof DROPDOWN | typeof CONTEXT }) {
	const { Item, Separator, Shortcut } = parts;
	const touch = useTouch();
	const where = whereIs(cell).kind;
	const bare = { cell, params: {} };
	const add = () =>
		inViewer
			? openAddPage(cell, (made) => follow({ cell: made, params: {} }, cell))
			: openAddPage(cell);
	const link = () => window.location.origin + cellHref(cell, withParams(bare).params);
	return (
		<>
			{where !== "full" ? (
				<Item onSelect={() => openInFull(bare)}>
					<Maximize2 />
					{where === "none" ? "Open" : "Open in full"}
				</Item>
			) : null}
			{where === "none" || where === "tray" ? (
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
			{touch || where === "tray" || staysOnStage(cell) ? null : (
				<Item onSelect={() => openInTray(bare)}>
					<PictureInPicture2 />
					{OPEN_IN_TRAY}
				</Item>
			)}
			<Separator />
			<Item onSelect={() => void copyWithToast(link())}>
				<Link />
				Copy link
			</Item>
			{page ? (
				<Item onSelect={add}>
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

/** The rows, for a kit dropdown that is there already. */
export function CellDropdownItems(of: MenuOf) {
	return <Items {...of} parts={DROPDOWN} />;
}

/** The rows, for a kit context menu that is there already. */
export function CellContextItems(of: MenuOf) {
	return <Items {...of} parts={CONTEXT} />;
}

/** What a kit `DropdownMenu` holds for a Cell, beside its trigger. */
export function CellDropdownContent({ align, ...of }: MenuOf & { align: "start" | "end" }) {
	return (
		<DropdownMenuContent align={align} className={cellMenu}>
			<CellDropdownItems {...of} />
		</DropdownMenuContent>
	);
}

/** The menu on a right-click anywhere on `children`, one element. */
export function CellContextMenu({ children, ...of }: MenuOf & { children: React.ReactNode }) {
	return (
		<ContextMenu>
			<ContextMenuTrigger asChild>{children}</ContextMenuTrigger>
			<ContextMenuContent className={cellMenu}>
				<CellContextItems {...of} />
			</ContextMenuContent>
		</ContextMenu>
	);
}
