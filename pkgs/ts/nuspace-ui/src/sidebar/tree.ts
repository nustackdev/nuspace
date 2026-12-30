// The rows of the tree: what the server sent, flattened into the rows the
// folds show. Off a flat list the rows are a `role="tree"` with one tab stop
// and the usual four arrows.

import type { Props } from "@nustackdev/ui-core";
import { type Branch, cellProp, inProp, type ListedCell, ROOT } from "../core/wire";

/** A Cell that shows. */
export type CellRow = {
	id: string;
	look: ListedCell;
	depth: number;
	/** Whether it stays where it is and takes nothing in: for itself, or for one it is inside of. */
	fixed: boolean;
	/** Whether its children show. Never for one that has none. */
	open: boolean;
	/** The row it hangs under, null at the top. */
	parent: string | null;
	/** 1-based position among its siblings, which is what aria-posinset means. */
	pos: number;
	/** Number of siblings, for aria-setsize: -1 while there are more than show. */
	size: number;
};

/** The row after the children of `more`, that has the next ones show too. */
export type MoreRow = { more: string; depth: number };

export type TreeRow = CellRow | MoreRow;

/** The children of `id` that are there, null for a branch that is not: folded, or on its way. */
export function branch(props: Props, id: string): Branch | null {
	const held = props[inProp(id)] as Branch | null | undefined;
	return Array.isArray(held?.cells) ? held : null;
}

/** A listed Cell, null when it is not listed. */
export function listed(props: Props, id: string): ListedCell | null {
	return (props[cellProp(id)] as ListedCell | undefined) ?? null;
}

/** What the body's focus addresses a row by. */
export function rowKey(row: TreeRow): string {
	return "more" in row ? `+more/${row.more}` : row.id;
}

/** Every row in the order drawn, off the props of the `cells` node and the Cells that are unfolded. */
export function treeRows(props: Props, unfolded: ReadonlySet<string>): TreeRow[] {
	const out: TreeRow[] = [];
	// A Cell that moves can be in two branches for a moment: its first place counts.
	const seen = new Set<string>();
	const walk = (parent: string | null, depth: number, inFixed: boolean) => {
		const held = branch(props, parent ?? ROOT);
		if (!held) return;
		held.cells.forEach((id, i) => {
			const look = listed(props, id);
			if (!look || seen.has(id)) return;
			seen.add(id);
			const open = look.inside && unfolded.has(id);
			const size = held.more ? -1 : held.cells.length;
			const fixed = inFixed || look.fixed;
			out.push({ id, look, depth, fixed, open, parent, pos: i + 1, size });
			if (open) walk(id, depth + 1, fixed);
		});
		if (held.more) out.push({ more: parent ?? ROOT, depth });
	};
	walk(null, 0, false);
	return out;
}
