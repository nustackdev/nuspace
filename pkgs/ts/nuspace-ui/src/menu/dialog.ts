// Who asked for the plane dialog (./PlaneDialog.tsx), and with what.
//
// A plane's name and icon are edited in one place: a small dialog, the icon
// on top, the name under it. Every plane menu's "Rename..." and
// "Change icon..." open it (./PlaneMenuItems.tsx), and so does a Planes tree
// row's double click. A plane just made opens as it is, unnamed, with no
// dialog. The menus live in the sidebar, the panes and
// the tray, the dialog once in the shell, so the request is a module level
// store like the Add plane popup's (../sidebar/add.ts).
//
// What a save writes is the asker's (`PlaneEdit`): a pane sends its own
// ops, patched on its node at once; a tree row sends the sidebar's. The
// dialog decides what changed (`renameTo`, the icon as picked) and calls
// only those.

import { useSyncExternalStore } from "react";
import { slugName } from "../core/names";

/** What the dialog edits, and how the place asking writes it. */
export type PlaneEdit = {
	/** The plane's name as it stands, "" while it has none. */
	name: string;
	/** Its stored icon, "" for its gricon. */
	icon: string;
	/** A changed, non-empty name, as a slug. */
	rename: (title: string) => void;
	/** A changed icon, "" for the gricon. */
	setIcon: (icon: string) => void;
	/**
	 * The names its siblings hold, where the asker knows them, so a clash
	 * shows before the server refuses it. Unset, no clash is caught here.
	 */
	taken?: readonly string[];
};

export type PlaneDialogRequest = PlaneEdit & {
	planeId: string;
	/** What it opens on: the name field, or the icon picker. */
	focus: "name" | "icon";
	/** Where focus goes as it closes, in place of where it came from. */
	onDone?: () => void;
};

/** The open request, numbered: a new number is a fresh dialog, never the last one's draft. */
export type OpenPlaneDialog = PlaneDialogRequest & { seq: number };

let request: OpenPlaneDialog | null = null;
let seq = 0;
const subscribers = new Set<() => void>();

function emit(): void {
	for (const cb of subscribers) cb();
}

function subscribe(cb: () => void): () => void {
	subscribers.add(cb);
	return () => subscribers.delete(cb);
}

/** Open the dialog for `req`, in place of any open one. */
export function openPlaneDialog(req: PlaneDialogRequest): void {
	seq += 1;
	request = { ...req, seq };
	emit();
}

/** Close it. */
export function closePlaneDialog(): void {
	if (!request) return;
	request = null;
	emit();
}

/** The open request, null while the dialog is shut. */
export function usePlaneDialog(): OpenPlaneDialog | null {
	return useSyncExternalStore(
		subscribe,
		() => request,
		() => request,
	);
}

/**
 * What is wrong with a typed name, as the name field says it, or null. A
 * plane without a name may stay without one; one with a name may not lose it.
 */
export function nameError(
	typed: string,
	current: string,
	taken: readonly string[] = [],
): string | null {
	const next = slugName(typed);
	if (typed.trim() === "") return current === "" ? null : "A plane needs a name";
	if (!next) return "Use letters, digits, -, _ or .";
	if (next !== slugName(current) && taken.includes(next)) {
		return `Another plane here is named ${next}`;
	}
	return null;
}

/** What a typed name saves as: its slug, or null for no rename (empty, or the name it has). */
export function renameTo(typed: string, current: string): string | null {
	const next = slugName(typed);
	return next && next !== slugName(current) ? next : null;
}
