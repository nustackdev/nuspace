// A pane's own id: what names a pane on the client, apart from the plane it
// shows. The DOM (`data-pane`), the scroll into view and the React keys read
// it; its node lives at `<stage>/panes/<pane id>` (./state.ts).
//
// Today the server keys panes by the plane they show (`Conn.Tab.panes`,
// `planes.open`, the desks' items), so a pane's id is its plane's id and a
// plane shows at most once per tab. This is the one seam to change when the
// server gives panes their own ids: every client caller already goes
// through it.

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
