// The plane menu's destination rows, one table for every surface: the
// desktop menus (./PlaneMenuItems.tsx) and the phone's sheet and tray
// (../mobile/). Their labels, their icons, and which a plane shows now.
// What they do is ../core/open.ts, and Open to the side, desktop's alone,
// ../desk/open.ts. Kept apart from the menu so the phone takes the table
// without the desktop's drag and drop.

import {
	Columns3,
	FileText,
	type LucideIcon,
	Maximize2,
	PanelRight,
	PictureInPicture2,
} from "lucide-react";
import { openFocus, openInFull, openInNewDesk, openInTray, trayless, whereIs } from "../core/open";

/** A destination row: every place shows them all, in this order. */
export type OpenRow = "open" | "full" | "side" | "tray" | "desk";

/** The destination rows' labels, in menu order. */
export const OPEN_ROWS: Readonly<Record<OpenRow, string>> = {
	open: "Open",
	full: "Open in full",
	side: "Open to the side",
	tray: "Open in tray",
	desk: "Open in a new desk",
};

/** Each destination row's icon, on every surface, the phone's too. */
export const OPEN_ICONS: Readonly<Record<OpenRow, LucideIcon>> = {
	open: FileText,
	full: Maximize2,
	side: PanelRight,
	tray: PictureInPicture2,
	desk: Columns3,
};

/** A row the phone has too: all but Open to the side. */
export type PhoneRow = Exclude<OpenRow, "side">;

/** What each row but Open to the side does to plane `plane`. */
export const OPEN_ACTS: Readonly<Record<PhoneRow, (plane: string) => void>> = {
	open: openFocus,
	full: openInFull,
	tray: openInTray,
	desk: openInNewDesk,
};

/** The rows a plane leaves out where it is: the spot it is in already. Open stays everywhere. */
const HERE: Readonly<Record<string, readonly OpenRow[]>> = {
	none: [],
	full: ["full"],
	desk: ["side", "desk"],
	tray: ["tray"],
};

/**
 * The destination rows plane `plane` shows now, in order, by where it is on
 * screen (../core/open.ts `whereIs`), never by the menu asking: all but the
 * spot it is in already (`HERE`), and no Open in tray on home's own plane
 * shown full (`trayless`).
 */
export function openRows(plane: string): OpenRow[] {
	const here = HERE[whereIs(plane).kind];
	return (Object.keys(OPEN_ROWS) as OpenRow[]).filter(
		(row) => !here.includes(row) && (row !== "tray" || !trayless(plane)),
	);
}

/** The rows the phone shows plane `plane` now: `openRows` but Open to the side. */
export function phoneRows(plane: string): PhoneRow[] {
	return openRows(plane).filter((row): row is PhoneRow => row !== "side");
}
