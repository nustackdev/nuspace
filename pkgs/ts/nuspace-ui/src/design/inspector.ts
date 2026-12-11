// The inspector's class recipes: the read-only viewer for a plane without
// UI (../viewer/Inspector.tsx). Its sections run down the content track on
// the cells' tracks, so a plane reads the same edge whichever viewer draws
// it. The plane's name is the pane header's. Nothing in it takes a caret or
// a click: no hover ink, no text cursor.

import { cn } from "@nustackdev/ui-kit";
import { docContentTrack, docPlaneWidth, docRow, type PlaneWidth } from "./document";

/**
 * The column of sections at the plane's width, a section's air between
 * them. No pad of its own: the pane's frame is the air around it, as it is
 * around the cells.
 */
export function inspectorColumn(width: PlaneWidth = "doc"): string {
	return cn(docPlaneWidth(width), "flex flex-col gap-6");
}

/** One section: a row of the plane's grid, its content on the cells' text edge. */
export const inspectorSection = docRow;
export const inspectorSectionBody = cn(docContentTrack, "flex flex-col gap-2");

/** A section's heading line: what it is, and a count beside it. */
export const inspectorHeading = "flex items-baseline gap-2";

/** The cells, one card each, top to bottom. */
export const inspectorCells = "flex flex-col gap-2";

/** A cell card's head line: its name, then its classes. */
export const inspectorCellHead = "flex min-w-0 flex-wrap items-center gap-1.5";

/** A row of class badges. */
export const inspectorClasses = "flex flex-wrap gap-1";
