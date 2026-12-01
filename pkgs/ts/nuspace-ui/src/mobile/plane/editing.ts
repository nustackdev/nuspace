// Editing a plane's cells: the mode where a tap on a cell opens its options
// sheet (./CellSheet.tsx) instead of reaching what the cell draws.
//
// Outside it a cell is only its content, and the phone's own long-press
// (select, copy, look up) and whatever the cell does with a touch stay
// theirs. Inside it each cell's content is inert and the whole cell is one
// tap target. Edit cells in the plane's ⋯ sheet (./PlaneInfoSheet.tsx) goes
// in, the header's Done or the system back comes out. The dock stays away
// meanwhile.
//
// Like the sidebar it is a mark on the history entry (the kit's
// `History.pushMark`), its value the plane being edited: entering pushes the
// entry the tab is on again with the mark, so back leaves the mode, forward
// comes back to it, and a mode can never outlive the plane it was for. A
// reload while editing lands on a stale mark, which the shell settles.

import { History, useMark } from "@nustackdev/ui-kit";

/** The mark the editing entry carries: the plane's id. */
export const EDITING_MARK = "editing";

/** The plane a mark's value names; null for none. */
function planeOf(value: unknown): string | null {
	return typeof value === "string" && value ? value : null;
}

/** The plane whose cells are being edited, re-rendering as the mode comes and goes. */
export function useEditing(): string | null {
	return planeOf(useMark(EDITING_MARK));
}

/** The plane whose cells are being edited now; null when none is. */
export function editingNow(): string | null {
	return planeOf(History.mark(EDITING_MARK));
}

/**
 * Edit `plane`'s cells: the entry pushed again with the mark. Editing it
 * already: nothing. Another plane's mode turns into this one's in place.
 */
export function editCells(plane: string): void {
	History.pushMark(EDITING_MARK, plane);
}

/** Leave the mode: back off its entry. Not editing: nothing. */
export function doneEditing(): void {
	History.dropMark(EDITING_MARK);
}
