// A side rail of a plane: the left or right area beside the body, one column
// of cells drawn by the plane (`children`), in a scroll of its own.
//
// Its width and whether it is folded are this browser's (./rails.ts). The
// hairline on its body side is its resize handle: a drag previews the width
// and keeps it on release (the kit's `trackDrag`, a press that never travels
// is no resize). The ‹ / › in its head folds it to the pane's edge, a narrow
// strip whose › / ‹ unfolds it again. A pane narrow enough starts it folded.
//
// The rail is an area as the drag reads it (`LAYOUT_AREA`), folded too: a
// folded rail draws no rows, so a drop lands on its edge zone instead
// (./Zones.tsx), last in the rail.

import { IconButton, ScrollArea, trackDrag } from "@nustackdev/ui-kit";
import { ChevronLeft, ChevronRight } from "lucide-react";
import type * as React from "react";
import { useState } from "react";
import {
	docRail,
	docRailColumn,
	docRailFolded,
	docRailHandle,
	docRailHead,
	docRailScroll,
} from "../../design";
import { LAYOUT_AREA } from "./drag";
import { clampRail, type RailSide, setRail, useRail } from "./rails";

/** What a rail is called, on its buttons. */
export const RAIL_NAME: Record<RailSide, string> = { left: "left rail", right: "right rail" };

export function Rail({
	plane,
	side,
	narrow,
	children,
}: {
	plane: string;
	side: RailSide;
	/** The pane is narrow: a rail nobody unfolded starts folded. */
	narrow: boolean;
	/** Its cells, as the plane draws them. */
	children: React.ReactNode;
}) {
	const rail = useRail(plane, side, narrow);
	// The width a resize shows while it drags, kept on release.
	const [live, setLive] = useState<number | null>(null);
	const [dragging, setDragging] = useState(false);
	const name = RAIL_NAME[side];
	const area = { [LAYOUT_AREA]: side };

	if (rail.folded) {
		return (
			<div className={docRailFolded(side)} {...area} data-rail-folded="">
				<div className="flex h-7 items-center">
					<IconButton
						variant="ghost"
						size="sm"
						aria-label={`Show the ${name}`}
						tip={`Show the ${name}`}
						tipSide={side === "left" ? "right" : "left"}
						onClick={() => setRail(plane, side, { folded: false })}
						data-rail-unfold={side}
					>
						{side === "left" ? <ChevronRight /> : <ChevronLeft />}
					</IconButton>
				</div>
			</div>
		);
	}

	const width = live ?? rail.width;
	const resize = (e: React.PointerEvent) => {
		// From the width it shows: a narrow pane may hold it under the one kept.
		const from = e.currentTarget.parentElement?.offsetWidth || rail.width;
		let last = from;
		const started = trackDrag(
			e,
			"x",
			(delta) => {
				last = clampRail(from + (side === "left" ? delta : -delta));
				setDragging(true);
				setLive(last);
			},
			() => {
				setDragging(false);
				setLive(null);
				setRail(plane, side, { width: last });
			},
		);
		// Not a press for the pane's box selection.
		if (started) e.stopPropagation();
	};

	return (
		<div className={docRail} style={{ width }} {...area} data-rail={side}>
			<div className={docRailHead(side)}>
				<IconButton
					variant="ghost"
					size="sm"
					aria-label={`Hide the ${name}`}
					tip={`Hide the ${name}`}
					tipSide={side === "left" ? "right" : "left"}
					onClick={() => setRail(plane, side, { folded: true })}
					data-rail-fold={side}
				>
					{side === "left" ? <ChevronLeft /> : <ChevronRight />}
				</IconButton>
			</div>
			<ScrollArea className={docRailScroll}>
				<div className={docRailColumn}>{children}</div>
			</ScrollArea>
			{/* Mouse only: hidden from assistive tech, like the desk's handles. */}
			<div
				aria-hidden
				className={docRailHandle(side)}
				data-dragging={dragging ? "" : undefined}
				data-rail-handle={side}
				onPointerDown={resize}
			/>
		</div>
	);
}
