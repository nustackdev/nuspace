// Solo: one plane fills the stage, outside any desk. The orchestrator for a
// plane url (../core/router.ts). It has no header of its own beyond its
// pane's, and nothing to close.
//
// It takes a drop anywhere on its pane, which makes a new desk of the two
// (../desk/dnd.ts `dropOnSolo`), but in its middle, which opens the dropped
// plane full (../stage/drop.tsx), drawn as the region the drop makes.

import { type ReactNode, useRef } from "react";
import { stageArea, stageOne } from "../design";
import { DropRegion } from "../stage/DropRegion";
import type { StageDrop } from "../stage/drop";

export function Solo({
	plane,
	pane,
	drop,
}: {
	plane: string;
	/** The pane showing a plane, as the stage draws one. */
	pane: (plane: string) => ReactNode;
	drop: StageDrop;
}) {
	// What the drop region measures against: the solo pane's box.
	const host = useRef<HTMLDivElement | null>(null);
	return (
		<div className={stageArea}>
			<div ref={host} className={stageOne} {...drop.props}>
				{pane(plane)}
				<DropRegion aim={drop.aim} refused={drop.refused} host={host} />
			</div>
		</div>
	);
}
