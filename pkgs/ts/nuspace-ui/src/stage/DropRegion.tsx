// The drop target on the stage, drawn as the region the drop makes
// (../design `deskDropRegion`), labeled with what it does:
//
//   a pane's left / right edge, in a strip    "New column": the half of its
//                                             column, the column's full height
//   a pane's top / bottom half, in a strip    "Place above" / "Place below":
//                                             the half of the pane
//   a plane item's or solo plane's edge       "Open to the side": the half of it
//   a plane item's or solo plane's half       "Place above" / "Place below"
//   the stage's middle                        "Open in full": the whole stage
//                                             as seen, scrolled or not
//
// The labels are the drag table's (../desk/dnd.ts `dropSays`), shared with
// the sidebar, and the middle's the plane menu's own (../menu/openRows.ts). A refused target (`refused`, dnd `whyNot`) is drawn over the
// whole pane it points at, neutral and dashed, saying why.
//
// One region per host, measured against it: the strip's columns (so it
// scrolls with them) or the solo pane's box. It glides from one target to
// the next and is placed, not flown in, when it appears. An empty desk's
// region is the whole desk (`deskEmptyAim`), drawn by the desk itself.

import { Badge, cn } from "@nustackdev/ui-kit";
import { type RefObject, useLayoutEffect, useRef, useState } from "react";
import { deskDropGlide, deskDropRefused, deskDropRegion } from "../design";
import { dragging, dropSays } from "../desk/dnd";
import type { StageAim } from "../desk/drag";
import { OPEN_ROWS } from "../menu/openRows";
import { paneIdOf } from "../pane/id";

type Box = { left: number; top: number; width: number; height: number };

/** How far inside its region the drawn region sits, px. None: flat panes, square regions on their edges. */
const INSET = 0;

/**
 * The region a drop on `aim` makes, in `host`'s box, or null when it draws
 * none. `whole`: the whole pane it points at, for a refused one.
 */
function regionOf(host: HTMLElement, aim: StageAim, whole: boolean): Box | null {
	let el: Element | null = null;
	let edge: "left" | "right" | "top" | "bottom" | null = null;
	if (aim.kind === "full") {
		// The stage as seen: a strip's columns scroll inside it.
		el = host.closest("[data-desk]") ?? host;
	} else if (aim.kind === "onto") {
		el = host.querySelector("[data-pane]");
		edge = aim.edge;
	} else if (aim.kind === "strip" && "plane" in aim.drop) {
		const plane = aim.drop.plane;
		const pane = [...host.querySelectorAll<HTMLElement>("[data-pane]")].find(
			(p) => p.dataset.pane === paneIdOf(plane),
		);
		edge = aim.drop.edge;
		el =
			!whole && (edge === "left" || edge === "right")
				? (pane?.closest("[data-column]") ?? null)
				: (pane ?? null);
	} else return null;
	if (!el) return null;
	const h = host.getBoundingClientRect();
	const r = el.getBoundingClientRect();
	let { left, top, width, height } = {
		left: r.left - h.left,
		top: r.top - h.top,
		width: r.width,
		height: r.height,
	};
	if (whole || edge === null) {
		// The pane, or the stage, as it is.
	} else if (edge === "left" || edge === "right") {
		width /= 2;
		if (edge === "right") left += width;
	} else {
		height /= 2;
		if (edge === "bottom") top += height;
	}
	return {
		left: left + INSET,
		top: top + INSET,
		width: Math.max(0, width - 2 * INSET),
		height: Math.max(0, height - 2 * INSET),
	};
}

/** The region of the drop `aim` points at inside `host`, null at rest. */
export function DropRegion({
	aim,
	refused = null,
	host,
}: {
	aim: StageAim | null;
	/** Why `aim` takes no drop, null for one that does. */
	refused?: string | null;
	host: RefObject<HTMLElement | null>;
}) {
	const [box, setBox] = useState<Box | null>(null);
	useLayoutEffect(() => {
		setBox(aim && host.current ? regionOf(host.current, aim, !!refused) : null);
	}, [aim, refused, host]);
	// Shown on the last paint: only then does it glide to the next target.
	const shown = useRef(false);
	const glide = shown.current;
	useLayoutEffect(() => {
		shown.current = box !== null;
	}, [box]);
	if (!aim || !box) return null;
	return (
		<div
			aria-hidden
			data-drop-region=""
			data-refused={refused ? "" : undefined}
			className={cn(refused ? deskDropRefused : deskDropRegion, glide && deskDropGlide)}
			style={box}
		>
			{refused ? (
				<Badge variant="outline">{refused}</Badge>
			) : (
				<Badge>{aim.kind === "full" ? OPEN_ROWS.full : dropSays(dragging(), aim).label}</Badge>
			)}
		</div>
	);
}
