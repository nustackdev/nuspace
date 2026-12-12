// The plane menu's destination rows, one table for every surface: the
// desktop menus and the phone's (./PlaneMenuItems.tsx draws both). Their
// labels, their icons, and which a plane shows now. What they do is
// ../core/open.ts, and Open to the side ../desk/open.ts. Restart's label and
// icon live here too: every plane menu draws it alike.
//
// One order everywhere: Open (a sidebar row's) or Open in full, then the
// desk pair, Open to the side and Open in a new desk, then Open in tray. A
// row that does not apply is left out; the rest keep their order.
//
// Two rows are the desktop's alone (`DesktopRow`): Open to the side lays out
// a desk by the drag table, which the phone never loads, and the phone shows
// no tray. A desktop menu hands their moves (../desk/open.ts
// `DESKTOP_MOVES`); a menu without them leaves both rows out.

import {
	Columns3,
	FileText,
	type LucideIcon,
	Maximize2,
	PanelRight,
	PictureInPicture2,
	RotateCcw,
} from "lucide-react";
import { openInFull, openInNewDesk, trayless, whereIs } from "../core/open";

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

/** Each destination row's icon, on every surface. */
export const OPEN_ICONS: Readonly<Record<OpenRow, LucideIcon>> = {
	open: FileText,
	full: Maximize2,
	side: PanelRight,
	desk: Columns3,
	tray: PictureInPicture2,
};

/** A row only the desktop offers: Open to the side and Open in tray. */
export type DesktopRow = "side" | "tray";

/** A row every device offers. */
export type PlainRow = Exclude<OpenRow, DesktopRow>;

/** What each row every device offers does to plane `plane`. Open is a tree row's click: full. */
export const OPEN_ACTS: Readonly<Record<PlainRow, (plane: string) => void>> = {
	open: openInFull,
	full: openInFull,
	desk: openInNewDesk,
};

/** The desktop rows' moves, handed by a desktop menu (../desk/open.ts `DESKTOP_MOVES`). */
export type DesktopMoves = Readonly<Record<DesktopRow, (plane: string) => void>>;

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
 * Off the desktop (`desktop` false) Open to the side and Open in tray are
 * left out too.
 */
export function openRows(plane: string, sidebar = false, desktop = true): OpenRow[] {
	const here = HERE[whereIs(plane).kind];
	const skip: OpenRow = sidebar ? "full" : "open";
	return (Object.keys(OPEN_ROWS) as OpenRow[]).filter(
		(row) =>
			row !== skip &&
			!here.includes(row) &&
			(desktop || !isDesktopRow(row)) &&
			(row !== "tray" || !trayless(plane)),
	);
}

/** Whether `row` is one only the desktop offers. */
export function isDesktopRow(row: OpenRow): row is DesktopRow {
	return row === "side" || row === "tray";
}

/** A plane's Restart: one label and one icon on every menu that has it. */
export const RESTART = "Restart";
export const RestartIcon: LucideIcon = RotateCcw;
