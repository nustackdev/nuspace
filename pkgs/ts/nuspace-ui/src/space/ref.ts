// SpaceRef, the browser half: the core ops, sent. Mirrors
// `nuspace/web/refs/space.py`.
//
// Every write any surface makes to the space goes out here, whatever the
// surface: a rename from a sidebar row, a slot's header or the phone is the
// same `rename`. One event is one core op on the server, which toasts a
// refusal. Entry ops address a node with its parent (`{id, parent}`), node
// ops the node alone (`{id}`).
//
// Events are the kit's (`emit`): `{event, ...fields}` on the SpaceRef node's
// own path, sent only while the server watches that event, so a space whose
// device has not bound an op yet drops it here and never costs a frame.
// `canSend` says the same up front, for a surface that hides what it cannot do.
//
// Two events are asks: `info` and `targets` carry a throwaway token and the
// server answers once under it (`answer`, ./store.ts). A create answers the
// same way it always has, as `created` on the toast ref (./create.ts).
//
// Optimistic where a surface shows the change at once: a rename and an icon
// patch the store's node now, and the next `set_nodes` confirms them.

import { emit, isWatched } from "@nustackdev/ui-kit";
import { useWatched } from "../core/watched";
import { createToken } from "./create";
import { onAnswer, patchSpaceNode, spacePath } from "./store";

/** Where a placed thing goes: before or after a sibling, neither for the end. */
export type Anchor = { before?: string; after?: string };

/** The anchor that puts an item at `index` of `others` (the item itself left out). */
export function anchorAt(others: readonly string[], index: number): Anchor {
	return index >= 0 && index < others.length ? { before: others[index] } : {};
}

/** Every SpaceRef event, with its fields. */
export type SpaceEvents = {
	/** Make a plane or a cell under `parent`, from `spec` or the starter program. */
	create: {
		token: string;
		parent: string;
		kind: "plane" | "cell";
		spec?: string;
		name?: string;
	} & Anchor;
	rename: { id: string; parent: string; name: string };
	/** A stored icon spelling, "" for the gricon. */
	set_icon: { id: string; icon: string };
	/** One commit: if one cannot go, none does. Undone by `restore`. */
	remove: { ids: string[]; parent: string };
	restore: { ids: string[]; parent: string };
	/** A reorder within `parent`. */
	move: { id: string; parent: string } & Anchor;
	/** To another parent, `to`. */
	transfer: { id: string; parent: string; to: string } & Anchor;
	set_prog: { id: string; source: string };
	set_classes: { id: string; classes: string[] };
	/** Run `id` again in slot `slot`'s run, the whole slot when that run is over. */
	restart: { slot: string; id: string };
	/** Ask what `id` is, and how it runs in `slot` when given. */
	info: { token: string; id: string; parent?: string; slot?: string };
	/** Ask where a cell may go: live, non-system planes of class `web`. */
	targets: { token: string };
	/** The full list of ids slot `slot` shows: what its frames are fed. */
	shown: { slot: string; ids: string[] };
};

export type SpaceEvent = keyof SpaceEvents;

/** Send one core op. */
export function send<K extends SpaceEvent>(event: K, fields: SpaceEvents[K]): void {
	emit(spacePath(), event, fields as Record<string, unknown>);
}

/** Whether the server takes `event` now. */
export function canSend(event: SpaceEvent): boolean {
	return isWatched(spacePath(), event);
}

/** Whether the server takes `event`, re-rendering when that changes. */
export function useCanSend(event: SpaceEvent): boolean {
	return useWatched(spacePath(), event);
}

/**
 * Ask `event` and return its token: the answer lands under it in the store
 * (`useAnswer`), and goes to `then` once when given.
 */
export function ask<K extends "info" | "targets">(
	event: K,
	fields: Omit<SpaceEvents[K], "token">,
	then?: (value: unknown) => void,
): string {
	const token = createToken();
	if (then) onAnswer(token, then);
	send(event, { ...fields, token } as SpaceEvents[K]);
	return token;
}

// -- The ops every surface calls -------------------------------------------

/** Rename `id` in `parent`, shown at once. */
export function renameNode(id: string, parent: string, name: string): void {
	patchSpaceNode(id, { name, title: name });
	send("rename", { id, parent, name });
}

/** Set `id`'s icon, shown at once. */
export function setNodeIcon(id: string, icon: string): void {
	patchSpaceNode(id, { icon });
	send("set_icon", { id, icon });
}

/** Remove `ids` from `parent`, with everything under them. */
export function removeNodes(ids: string[], parent: string): void {
	if (ids.length) send("remove", { ids, parent });
}

/** Bring `ids` back under `parent`: a delete's Undo. */
export function restoreNodes(ids: string[], parent: string): void {
	if (ids.length) send("restore", { ids, parent });
}

/** Put `id` under `to` at `anchor`: a reorder in place, a transfer across. */
export function placeNode(id: string, parent: string, to: string, anchor: Anchor = {}): void {
	if (to === parent) send("move", { id, parent, ...anchor });
	else send("transfer", { id, parent, to, ...anchor });
}

/** Replace `id`'s prog. */
export function setProg(id: string, source: string): void {
	patchSpaceNode(id, { source });
	send("set_prog", { id, source });
}

/** Run `id` again in slot `slot`. */
export function restartNode(slot: string, id: string): void {
	send("restart", { slot, id });
}
