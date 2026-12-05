// A node's icon, and the gricon it falls back to.
//
// `icon` is a stored icon string, spelled the kit's way ("lucide:<name>",
// "emoji:<char>", "gricon:<seed>", a bare lucide name, "" for none; the kit's
// `parseIcon` reads it). What nuspace adds is the default: a node always
// shows an icon, so one with none (or one that does not read) shows the
// gricon of its own id. Derived when drawn, never stored.
// A spec has no id: its gricon is seeded by its registered name.

import { type IconValue, parseIcon } from "@nustackdev/ui-kit";

// The mobile shell still imports the reader from here.
export { parseIcon };

/** Where the picker keeps this browser's recent picks: nuspace's own list, the key it always had. */
export const RECENT_ICONS = "nuspace.icons.recent";

/**
 * The part of an id a gricon is seeded by: after its last `_` or `-`.
 * `p_7f2a` seeds `7f2a`, `quiet-breeze-k3Xa9P` seeds `k3Xa9P`, `root` itself.
 */
export function seedOf(id: string): string {
	const cut = Math.max(id.lastIndexOf("_"), id.lastIndexOf("-"));
	const tail = id.slice(cut + 1);
	return tail || id;
}

/** The gricon a node with no icon of its own shows. */
export function griconOf(seed: string): IconValue {
	return { kind: "gricon", seed };
}

/** What a node shows: its own `icon`, else the gricon of its id. Never null. */
export function nodeIcon(own: unknown, id: string): IconValue {
	return parseIcon(own) ?? griconOf(seedOf(id));
}

/** What a spec shows: its own `icon`, else the gricon of its whole name. Never null. */
export function specIcon(own: unknown, name: string): IconValue {
	return parseIcon(own) ?? griconOf(name);
}
