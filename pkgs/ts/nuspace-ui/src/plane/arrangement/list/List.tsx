// Arrangement's List, the browser's half: the cells the prog holds, one per
// row in order, on the slot's scroller (../../../slot/host.ts). The prog's
// half is nuverse's `arrangement.List`.
//
// Composed from the props, one kit piece per prop:
//
//   viewport.virtualize.enabled  drawn through the kit's WindowedList: only
//                                the cells near the view mounted, the rest
//                                stood in for by their heights
//                                (../../viewport/virtualize.ts); off, every
//                                cell drawn plainly. Both through `ListItem`
//   always                       the kit's useScrollAnchor: what is in view
//                                stays put as cells land, leave or grow
//                                above it; windowed, each new range gets its
//                                pass in the same frame (`onLayout`)
//   viewport.follow bottom       the anchor's bottom mode: held at the end
//                                while the view is there, let go only by
//                                the person scrolling up
//   arrangement.lazy.enabled     the kit's useEdgeLoader: near an edge of
//                                the cells held, `onNearEdge` once until
//                                that edge's cell changes (the batch landed)
//
// A command to a cell goes through `handle` (../../viewport/virtualize.ts).

import {
	type Edge,
	useEdgeLoader,
	useScrollAnchor,
	WindowedList,
	type WindowedListHandle,
} from "@nustackdev/ui-kit";
import type * as React from "react";
import { type RefObject, useEffect, useState } from "react";
import { useSlotHost } from "../../../slot/host";
import type { Follow } from "../../base/ref";
import { CELL_ESTIMATE, CELL_OVERSCAN, useKeptRows } from "../../viewport/virtualize";
import { ListItem } from "./item";

/** How a List draws and scrolls, from its PlaneRef's props (../../base/face.tsx `usePlaneRef`). */
export type ListSettings = {
	/** Mount only the cells near the view. */
	virtualize: boolean;
	/** Ask for more near an edge. */
	lazy: boolean;
	follow: Follow;
	/** Near `edge` of the cells held, once per batch there. */
	onNearEdge: (edge: Edge) => void;
	/** Filled with the windowed list's handle; empty while drawn plainly. */
	handle: RefObject<WindowedListHandle | null>;
};

export type ListProps = ListSettings & {
	/** The cells held, in order. */
	ids: readonly string[];
	/** The plane's content: its items are what the anchor holds, its growth what it hears. */
	content: RefObject<HTMLElement | null>;
	/** The air between cells, inside each item. */
	spaced?: boolean;
	/** Draws cell `id`. */
	children: (id: string) => React.ReactNode;
};

/** Where the List scrolls, once its slot's elements are there; null outside a slot (the page). */
type Box = { scroller: HTMLElement | null; content: HTMLElement | null };

/**
 * The slot's scroller and the plane's content, read after the first commit:
 * both are an ancestor's, whose refs are set only after this one's layout
 * effects run. Undefined until then.
 */
function useBox(
	viewport: RefObject<HTMLElement | null>,
	content: RefObject<HTMLElement | null>,
): Box | undefined {
	const [box, setBox] = useState<Box | undefined>(undefined);
	useEffect(() => {
		const scroller = viewport.current;
		const body = content.current;
		setBox((was) =>
			was?.scroller === scroller && was?.content === body ? was : { scroller, content: body },
		);
	});
	return box;
}

export function List({
	ids,
	content,
	spaced = true,
	children,
	virtualize,
	lazy,
	follow,
	onNearEdge,
	handle,
}: ListProps) {
	const host = useSlotHost();
	const box = useBox(host.viewport, content);
	const scroller = box?.scroller ?? null;
	const anchor = useScrollAnchor(scroller, {
		content: box?.content ?? undefined,
		bottom: follow === "bottom",
	});
	const { pin } = anchor;
	// Asked to follow: to the end now, held there from then on.
	useEffect(() => {
		if (scroller && follow === "bottom") pin();
	}, [scroller, follow, pin]);
	useEdgeLoader(scroller, {
		onNearEdge,
		startKey: ids[0] ?? null,
		endKey: ids.at(-1) ?? null,
		enabled: lazy,
	});
	useKeptRows(ids, virtualize);

	if (!virtualize)
		return (
			<div data-plane-list="">
				{ids.map((id, i) => (
					<ListItem key={id} id={id} marked spaced={spaced && i > 0}>
						{children(id)}
					</ListItem>
				))}
			</div>
		);
	// Windowed, the list needs its scroller before it can say what is in view.
	if (box === undefined) return null;
	return (
		<WindowedList
			data-plane-list=""
			keys={ids}
			scroller={scroller}
			estimate={CELL_ESTIMATE}
			overscan={CELL_OVERSCAN}
			handle={handle}
			onLayout={anchor.correct}
		>
			{(id, i) => (
				<ListItem id={id} marked={false} spaced={spaced && i > 0}>
					{children(id)}
				</ListItem>
			)}
		</WindowedList>
	);
}
