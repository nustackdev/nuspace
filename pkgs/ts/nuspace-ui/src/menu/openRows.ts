// The plane menu's destination rows, one table for every surface: the
// desktop menus (./PlaneMenuItems.tsx) and the phone's sheet and tray
// (../mobile/). Their labels, their icons, and which a plane shows now.
// What they do is ../core/open.ts, and Open to the side, desktop's alone,
// ../desk/open.ts. Kept apart from the menu so the phone takes the table
// without the desktop's drag and drop. Restart's label and icon live here
// too, for the same reason: every plane menu and sheet draws it alike.
//
// One order everywhere: Open (a sidebar row's) or Open in full, then the
// desk pair, Open to the side and Open in a new desk, then Open in tray. A
// row that does not apply is left out; the rest keep their order.

import {
	Columns3,
	FileText,
	type LucideIcon,
	Maximize2,
	PanelRight,
	PictureInPicture2,
	RotateCcw,
} from "lucide-react";
import { openInFull, openInNewDesk, openInTray, trayless, whereIs } from "../core/open";

/** A destination row, in menu order. Open is a sidebar row's alone. */
export type OpenRow = "open" | "full" | "side" | "desk" | "tray";

/** The destination rows' labels, in menu order. */
export const OPEN_ROWS: Readonly<Record<OpenRow, string>> = {
	open: "Open",
	full: "Open in full",
	side: "Open to the side",
	desk: "Open in a new desk",
	tray: "Open in tray",
};

/** Each destination row's icon, on every surface, the phone's too. */
export const OPEN_ICONS: Readonly<Record<OpenRow, LucideIcon>> = {
	open: FileText,
	full: Maximize2,
	side: PanelRight,
	desk: Columns3,
	tray: PictureInPicture2,
};

/** A row the phone has too: all but Open to the side. */
export type PhoneRow = Exclude<OpenRow, "side">;

/** What each row but Open to the side does to plane `plane`. Open is a tree row's click: full. */
export const OPEN_ACTS: Readonly<Record<PhoneRow, (plane: string) => void>> = {
	open: openInFull,
	full: openInFull,
	desk: openInNewDesk,
	tray: openInTray,
};

/** The rows a plane leaves out where it is: the spot it is in already. */
const HERE: Readonly<Record<string, readonly OpenRow[]>> = {
	none: [],
	full: ["full"],
	desk: ["side", "desk"],
	tray: ["tray"],
};

/**
 * The destination rows plane `plane` shows now, in order, by where it is on
 * screen (../core/open.ts `whereIs`): all but the spot it is in already
 * (`HERE`), and no Open in tray on home's own plane shown full (`trayless`).
 * Open is a sidebar row's alone (`sidebar`), and full there, so a sidebar
 * row has no Open in full beside it; elsewhere the plane is open already.
 */
export function openRows(plane: string, sidebar = false): OpenRow[] {
	const here = HERE[whereIs(plane).kind];
	const skip: OpenRow = sidebar ? "full" : "open";
	return (Object.keys(OPEN_ROWS) as OpenRow[]).filter(
		(row) => row !== skip && !here.includes(row) && (row !== "tray" || !trayless(plane)),
	);
}

/** The rows the phone shows plane `plane` now: `openRows` but Open to the side. */
export function phoneRows(plane: string, sidebar = false): PhoneRow[] {
	return openRows(plane, sidebar).filter((row): row is PhoneRow => row !== "side");
}

/** A plane's Restart: one label and one icon on every menu and sheet that has it. */
export const RESTART = "Restart";
export const RestartIcon: LucideIcon = RotateCcw;
