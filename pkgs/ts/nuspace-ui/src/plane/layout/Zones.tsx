// The drop zones at a pane's edges: one per area a drag has no rows to aim
// at, an empty area or a folded rail, shown only while a cell is dragged
// and only on a pane that takes it (its own plane, or one that takes cells
// from others: `LAYOUT_TAKES`). Nothing shows at rest: an empty area takes
// no space.
//
// A zone is a hit band on its edge (`LAYOUT_ZONE`), read by the drag's aim
// (./drag.ts `aimAt`) as the `area` spot: the cell lands as the area's only
// row, or last in it. Aimed, it draws the drop region every drop target
// draws, saying where it lands.
//
// Drawn by the pane over its body (../../pane/Pane.tsx), so it covers what
// the pane shows however far the body is scrolled.

import { Badge } from "@nustackdev/ui-kit";
import { docZone, docZoneAimed, docZoneIdle, docZones } from "../../design";
import type { Layout } from "../types";
import { LAYOUT_ZONE, useDragMark, useDragSource } from "./drag";
import { AREA_LABEL } from "./names";
import { useRail } from "./rails";

/** The edge areas, in the order their zones are drawn. */
export const EDGE_AREAS = ["top", "left", "right", "bottom"] as const;
export type EdgeArea = (typeof EDGE_AREAS)[number];

/** Which edges of a pane take a zone: the areas with no rows, and the folded rails. */
export function zonesOf(layout: Layout, folded: { left: boolean; right: boolean }): EdgeArea[] {
	return EDGE_AREAS.filter(
		(a) => layout[a].length === 0 || ((a === "left" || a === "right") && folded[a]),
	);
}

export function Zones({
	plane,
	layout,
	takes,
	narrow,
}: {
	plane: string;
	/** The plane's layout as drawn, null while it has not landed. */
	layout: Layout | null;
	/** The plane takes cells from other planes (editable, not system, the web viewer). */
	takes: boolean;
	/** The pane is narrow: its rails start folded (./rails.ts). */
	narrow: boolean;
}) {
	const source = useDragSource();
	const mark = useDragMark(plane);
	const left = useRail(plane, "left", narrow).folded;
	const right = useRail(plane, "right", narrow).folded;
	if (!source || !layout || !(takes || source === plane)) return null;
	const zones = zonesOf(layout, { left, right });
	if (zones.length === 0) return null;
	return (
		<div className={docZones} aria-hidden data-zones="">
			{zones.map((area) => {
				const aimed = mark?.kind === "area" && mark.area === area;
				return (
					<div key={area} className={docZone(area)} {...{ [LAYOUT_ZONE]: area }}>
						{aimed ? (
							<div className={docZoneAimed}>
								<Badge>{AREA_LABEL[area]}</Badge>
							</div>
						) : (
							<span className={docZoneIdle(area)} />
						)}
					</div>
				);
			})}
		</div>
	);
}
