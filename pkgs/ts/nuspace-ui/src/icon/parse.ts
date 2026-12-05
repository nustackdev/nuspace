// A node's icon, and the gricon it falls back to.
//
// `icon` is a stored icon string, spelled the kit's way ("lucide:<name>",
// "emoji:<char>", "gricon:<seed>", a bare lucide name, "" for none); the kit's
// `Icon` reads and draws it. What nuspace adds is the default: a node always
// shows an icon, so one with none (or one that does not read) shows the
// gricon of its own id. Derived when drawn, never stored.
// A spec has no id: its gricon is seeded by its registered name.

import { GRICON_PREFIX, parseIcon } from "@nustackdev/ui-kit";

// The tab title and the mobile shell still import the reader from here.
export { parseIcon };

/** Where the picker keeps this browser's recent picks: nuspace's own list, the key it always had. */
export const RECENT_ICONS = "nuspace.icons.recent";

/**
 * The part of an id a gricon is seeded by: after its last `_` or `-`.
 * `quiet-breeze-k3Xa9P` seeds `k3Xa9P`, `root` itself.
 */
export function seedOf(id: string): string {
	const cut = Math.max(id.lastIndexOf("_"), id.lastIndexOf("-"));
	const tail = id.slice(cut + 1);
	return tail || id;
}

/** The gricon a node with no icon of its own shows, seeded by its id's tail. */
export function nodeGricon(id: string): string {
	return `${GRICON_PREFIX}${seedOf(id)}`;
}

/** The gricon a spec with no icon of its own shows, seeded by its whole name. */
export function specGricon(name: string): string {
	return `${GRICON_PREFIX}${name}`;
}
