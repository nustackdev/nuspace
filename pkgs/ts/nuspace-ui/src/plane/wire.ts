// The PlaneRef's wire names, the one list (protocol 3).
// Every name is `<category>.<member>`; the browser reads them from here and
// nowhere else, and the python wire test parses this file against
// `nuspace/web/refs/plane`, so the two halves never drift.

/** The protocol major this build reads. */
export const PROTOCOL = 3;

/**
 * Arrangement: how the cells are placed and reordered. A List's cells come
 * by change (`insert`, `remove`, `clear`, ../core/lists.ts), a Layout's as
 * its whole rows.
 */
export const ARRANGEMENT = {
	kind: "arrangement.kind",
	enabled: "arrangement.enabled",
	insert: "arrangement.insert",
	remove: "arrangement.remove",
	clear: "arrangement.clear",
	rows: "arrangement.rows",
	reorder: "arrangement.reorder",
} as const;

/** Membership: which cells the plane holds, added and removed. */
export const MEMBERSHIP = {
	addEnabled: "membership.add.enabled",
	removeEnabled: "membership.remove.enabled",
	add: "membership.add",
	added: "membership.added",
} as const;

/** Viewport: the scroll and the size of the plane's body on screen. */
export const VIEWPORT = {
	scrollEnabled: "viewport.scroll.enabled",
	screenEnabled: "viewport.screen.enabled",
	scrolled: "viewport.scrolled",
	resized: "viewport.resized",
	scrollTo: "viewport.scroll_to",
	follow: "viewport.follow",
	scroll: "viewport.scroll",
	size: "viewport.size",
} as const;

/** View: settings on the base, prog declared. */
export const VIEW = {
	width: "view.width",
	frame: "view.frame",
	gutter: "view.gutter",
} as const;
