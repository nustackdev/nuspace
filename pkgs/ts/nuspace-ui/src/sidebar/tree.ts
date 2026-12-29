// The rows of the Pages tree: what the server sent, flattened into the rows
// the folds show. Off a flat list the rows are a `role="tree"` with one tab
// stop and the usual four arrows.

import type { Props } from "@nustackdev/ui-core";
import { inProp, type Look, pageProp, ROOT } from "../core/wire";

/** One visible row, in the order drawn. */
export type VisibleRow = Look & {
	id: string;
	depth: number;
	open: boolean;
	/** Whether Pages are in it. Only known of an open one, null until it is. */
	hasKids: boolean | null;
	/** The row it hangs under, null at the top. */
	parent: string | null;
	/** 1-based position among its siblings, which is what aria-posinset means. */
	pos: number;
	/** Number of siblings, for aria-setsize. */
	size: number;
};

/** The Pages directly in `id`, null for a branch that is not there: folded, or on its way. */
export function branch(props: Props, id: string): string[] | null {
	const ids = props[inProp(id)];
	return Array.isArray(ids) ? ids : null;
}

/** How a listed Page looks, null when it is not listed. */
export function lookOf(props: Props, id: string): Look | null {
	return (props[pageProp(id)] as Look | undefined) ?? null;
}

/** Every visible row, off the props of the sidebar node and the Pages that are open. */
export function visibleRows(props: Props, open: ReadonlySet<string>): VisibleRow[] {
	const out: VisibleRow[] = [];
	// A Page that moves can be in two branches for a moment: its first place counts.
	const seen = new Set<string>();
	const walk = (parent: string | null, depth: number) => {
		const kids = (branch(props, parent ?? ROOT) ?? []).filter((id) => lookOf(props, id));
		kids.forEach((id, i) => {
			const look = lookOf(props, id);
			if (!look || seen.has(id)) return;
			seen.add(id);
			const isOpen = open.has(id);
			const inside = isOpen ? branch(props, id) : null;
			out.push({
				id,
				name: look.name,
				icon: look.icon,
				depth,
				open: isOpen,
				hasKids: inside && inside.length > 0,
				parent,
				pos: i + 1,
				size: kids.length,
			});
			if (isOpen) walk(id, depth + 1);
		});
	};
	walk(null, 0);
	return out;
}
