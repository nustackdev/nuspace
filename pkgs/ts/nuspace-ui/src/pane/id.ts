// A pane's own id: what names a pane, apart from the plane it shows. The
// DOM (`data-pane`), the scroll into view and the React keys read it; its
// node lives at `<stage>/panes/<pane id>` (./state.ts) and its cells' ui at
// `<stage>/cells/<pane id>/<cell id>` (../plane/cell/address.ts).
//
// The wire is by pane id: `planes.open` lists pane ids with the plane each
// shows (../core/shown.ts), and the server keeps one run per pane. A plane's
// pane is named by the plane's own id: the stage's (solo, a desk item, a
// strip's pane: the stage never shows one plane twice) and its tray's (the
// tray holds a plane once, ../tray/model.ts), so a plane moving between the
// stage and its tray keeps its pane and its run.

/** A pane's id. */
export type PaneId = string;

/** The id of a plane's pane: the one the stage shows it in, and its tray's. */
export function paneIdOf(plane: string): PaneId {
	return plane;
}

/** The plane the pane `id` shows, for a reader that has only the pane's id (a DOM lookup on the stage). */
export function planeOfPane(id: PaneId): string {
	return id;
}
