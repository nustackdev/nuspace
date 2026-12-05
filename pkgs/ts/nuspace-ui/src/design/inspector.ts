// The inspector's class recipes: the read-only viewer for a plane without
// UI (../viewer/Inspector.tsx). Its title sits where the web viewer's does,
// on the same tracks, and its sections run down the content track under it,
// so a plane reads the same edge whichever viewer draws it. Nothing in it
// takes a caret or a click: no hover ink, no text cursor.

import { cn } from "@nustackdev/ui-kit";
import { docContentTrack, docPlaneWidth, docRow, type PlaneWidth } from "./document";

/** The plane's icon beside its title: the web viewer's square, not a button. */
export const inspectorIcon =
	"mt-px flex size-10 shrink-0 items-center justify-center self-start text-text-muted";

/**
 * The title, read-only: the web viewer's title face without its editor
 * affordances. `text-display` is appended, not merged, for the reason
 * `docTitle` gives.
 */
export const inspectorTitle = `${cn(
	"block min-w-0 flex-1 px-doc-cell py-0.5",
	"font-bold text-text-primary whitespace-pre-wrap break-words",
)} text-display`;

/**
 * The column of sections under the title, at the plane's width: the cells'
 * column's lead above, a section's air between them.
 */
export function inspectorColumn(width: PlaneWidth = "doc"): string {
	return cn(docPlaneWidth(width), "flex flex-col gap-6 pt-doc-lead pb-doc-lead");
}

/** One section: a row of the plane's grid, its content on the cells' text edge. */
export const inspectorSection = docRow;
export const inspectorSectionBody = cn(docContentTrack, "flex flex-col gap-2 px-doc-cell");

/** A section's heading line: what it is, and a count beside it. */
export const inspectorHeading = "flex items-baseline gap-2";

/** The cells, one card each, top to bottom. */
export const inspectorCells = "flex flex-col gap-2";

/** A cell card's head line: its name, then its classes. */
export const inspectorCellHead = "flex min-w-0 flex-wrap items-center gap-1.5";

/** A row of class badges. */
export const inspectorClasses = "flex flex-wrap gap-1";
