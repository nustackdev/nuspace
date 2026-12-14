// The ordered lists the server keeps in step with this tab, by change.
//
// Every one speaks the same grammar (`nuspace/web/refs/lists.py`):
//
//   insert {ids, after}   `ids`, in this order, right after `after` ("" = first).
//                         An id held already moves there.
//   remove {ids}          let these go; an id not held is no change.
//   clear {}              let every id go.
//
// A list lives on a node of the tree as its keyed order (ui-core `order.ts`),
// so a remount keeps it and a reconnect, which erases the tree, takes it
// along. An op costs what it names: O(k log n) for k ids. Readers subscribe to
// the node's `children` scope and read the ids (`useListIds`), a count or a
// window, and wake only when that one list moves.
//
// The node holds the order and nothing under it: the ids are not children
// there, so every place is kept shown and a window counts them all.

import { type ChainStep, KeyedOrder, type Path } from "@nustackdev/ui-core";
import { shallowEqual, tree, useNodeSelect } from "@nustackdev/ui-kit";

/** The list ops, by the name after the list's prefix (`tree.insert` is `insert`). */
export type ListOp = "insert" | "remove" | "clear";

export const LIST_OPS: readonly ListOp[] = ["insert", "remove", "clear"];

const NO_IDS: string[] = [];

function idsOf(raw: unknown): string[] {
	return Array.isArray(raw) ? raw.map(String).filter(Boolean) : NO_IDS;
}

/**
 * Apply one op to `order` in place. Returns why it cannot apply (the order
 * untouched), or null once it did. An insert whose `after` the list does not
 * hold cannot apply: one serial follower sends every op, so that never
 * happens on a sound wire.
 */
export function applyList(order: KeyedOrder, op: string, payload: unknown): string | null {
	const p = (payload ?? {}) as Record<string, unknown>;
	if (op === "clear") {
		for (const id of [...order]) order.delete(id);
		return null;
	}
	const ids = idsOf(p.ids);
	if (op === "remove") {
		for (const id of ids) order.delete(id);
		return null;
	}
	if (op !== "insert") return `${op} is no list op`;
	const after = typeof p.after === "string" ? p.after : "";
	if (after && (ids.includes(after) || !order.has(after))) {
		return `after names ${after}, which the list does not hold`;
	}
	for (const id of ids) order.delete(id);
	const at = after ? order.indexOf(after) + 1 : 0;
	ids.forEach((id, i) => {
		order.insert(id, at + i, true);
	});
	return null;
}

/** Bring the node at `path` into being, untyped, when it is not there yet. */
export function ensureNode(path: Path): void {
	if (!tree.getIn(path)) tree.write(path.map((segment): ChainStep => [segment, null]));
}

/**
 * Apply one op to the list kept on the node at `path`, the node made when
 * missing. Returns why it cannot apply, or null once it did.
 */
export function applyListAt(path: Path, op: string, payload: unknown): string | null {
	ensureNode(path);
	const node = tree.getIn(path);
	if (!node) return "no node";
	const order = node.order ?? new KeyedOrder();
	const why = applyList(order, op, payload);
	if (why) return why;
	tree.setOrder(path, order);
	return null;
}

/** The ids the list at `path` holds now, outside render. */
export function listIds(path: Path): string[] {
	const order = tree.getIn(path)?.order;
	return order ? [...order] : NO_IDS;
}

/** The first id the list at `path` holds now, "" for none, outside render. O(log n). */
export function firstListId(path: Path): string {
	return tree.getIn(path)?.order?.at(0) ?? "";
}

/** The ids the list at `path` holds, in order. Re-renders only when that list moves. */
export function useListIds(path: Path): string[] {
	return useNodeSelect(
		path,
		(n) => {
			if (!n?.order?.size) return NO_IDS;
			return [...n.order];
		},
		"children",
		shallowEqual,
	);
}
