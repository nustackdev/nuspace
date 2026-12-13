// A slot's own id: what names a slot, apart from the plane it shows. The DOM
// (`data-pane`), the scroll into view and the React keys read it; its node
// lives at `<shell>/slots/<slot>` (./state.ts) and what it draws at
// `<shell>/ui/<slot>/...` (./address.ts).
//
// Opaque to the server, which never takes a slot for its plane. The browser
// mints it, and in v0 it is the plane's own id: the stage never shows a plane
// twice and the tray holds a plane once (../tray/model.ts), so a plane
// moving between the stage and its tray keeps its slot and its run.

/** A slot's id. */
export type SlotId = string;

/** The id of a plane's slot: the one the stage shows it in, and its tray's. */
export function slotIdOf(plane: string): SlotId {
	return plane;
}

/** The plane the slot `id` shows, for a reader that has only the slot's id (a DOM lookup on the stage). */
export function planeOfSlot(id: SlotId): string {
	return id;
}
