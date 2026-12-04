// A pane's own id: what names a pane, apart from the plane it shows. The
// DOM (`data-pane`), the scroll into view and the React keys read it; its
// node lives at `<stage>/panes/<pane id>` (./state.ts) and its cells' ui at
// `<stage>/cells/<pane id>/<cell id>` (../plane/cell/address.ts).
//
// The wire is by pane id: `planes.open` lists pane ids with the plane each
// shows (../core/shown.ts), and the server keeps one run per pane, so it
// can show one plane in two panes of a tab. The client does not yet: the
// stage, the desks and the tray never show one plane twice in a tab, so a
// pane's id is still its plane's id. This is the one seam to change when
// that lifts: every client caller already goes through it.

/** A pane's id. */
export type PaneId = string;

/** The id of the pane showing `plane`. */
export function paneIdOf(plane: string): PaneId {
	return plane;
}

/** The plane the pane `id` shows, for a reader that has only the pane's id (a DOM lookup). */
export function planeOfPane(id: PaneId): string {
	return id;
}
