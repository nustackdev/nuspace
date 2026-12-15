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
// server answers once under it (`answer`, ./store.ts); nothing keeps the
// answer, it goes to whoever asked. A create answers the
// same way it always has, as `created` on the toast ref (./create.ts).
//
// Optimistic where a surface shows the change at once: a rename patches the
// held entry rows, an icon the node row, a prog the source row, now, and the
// next `set_rows` confirms them. A refused one comes back as the true row,
// before the error toast, which puts it back: no rollback here.
//
// One event is no core op: `watch` (./store.ts), the rows this tab wants fed.

import { emit, isWatched } from "@nustackdev/ui-kit";
import { online } from "../core/connection";
import { createToken } from "./create";
import { cellKey, dropAnswer, onAnswer, patchRow, planeKey, spacePath } from "./store";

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
	/**
	 * Ask a page of where a cell may go (live, non-system planes of class
	 * `web`), newest first, past `before` ("" or left out: from the newest).
	 * Answered `{items, cursor}`; `cursor` "" once there is no more.
	 */
	targets: { token: string; before?: string };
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

/**
 * Ask `event`: the answer goes to `then` once, `undefined` when the session
 * ends before it lands, or at once when the ask cannot go out (the server
 * does not listen, or the tab is offline, which the send tells). Returns the
 * let go, for an asker that leaves first.
 */
export function ask<K extends "info" | "targets">(
	event: K,
	fields: Omit<SpaceEvents[K], "token">,
	then: (value: unknown) => void,
): () => void {
	const token = createToken();
	const goes = canSend(event) && online();
	if (goes) onAnswer(token, then);
	send(event, { ...fields, token } as SpaceEvents[K]);
	if (goes) return () => dropAnswer(token);
	then(undefined);
	return () => {};
}

// -- The ops every surface calls -------------------------------------------

/** Rename `id` in `parent`, shown at once. */
export function renameNode(id: string, parent: string, name: string): void {
	// Whichever it is, a plane or a cell of `parent`: only a held row moves.
	patchRow("entries", planeKey(id), { name });
	patchRow("entries", cellKey(parent, id), { name });
	send("rename", { id, parent, name });
}

/** Set `id`'s icon, shown at once. */
export function setNodeIcon(id: string, icon: string): void {
	patchRow("nodes", id, { icon });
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
	patchRow("sources", id, { source });
	send("set_prog", { id, source });
}

/** Run `id` again in slot `slot`. */
export function restartNode(slot: string, id: string): void {
	send("restart", { slot, id });
}
