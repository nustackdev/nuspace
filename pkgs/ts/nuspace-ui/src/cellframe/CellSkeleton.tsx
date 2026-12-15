// A cell's wait, as kit `Skeleton` lines: the frame's while its node is on
// the way, the program's while its view is.
//
// Neither flashes on a quick load: the name and lines hold their fire for
// the kit's skeleton delay (`useSkeletonDelay`), and show at once when they
// take over from another skeleton, so the frame's handing over to the view's
// never blinks through a blank wait. The frame's box is there from the start, so
// the frame holds its room (../design/cellframe.ts `cellFrameUndrawn`) while
// the lines wait; the view's box comes with its lines.

import { Skeleton, useSkeletonDelay } from "@nustackdev/ui-kit";
import {
	cellFrameName,
	docProgramLoading,
	docProgramLoadingLine,
	docProgramLoadingLineShort,
} from "../design";

export interface CellSkeletonProps {
	/** Whose wait: the frame's (its node) or the program's (its view). */
	part: "frame" | "view";
	/** The name the cell last had, over the lines. */
	name?: string;
}

export function CellSkeleton({ part, name }: CellSkeletonProps) {
	const shown = useSkeletonDelay();
	if (part === "view" && !shown) return null;
	const mark = part === "frame" ? { "data-frame-loading": "" } : { "data-view-loading": "" };
	return (
		<div className={docProgramLoading} aria-busy="true" {...mark}>
			{shown ? (
				<>
					{name ? <span className={cellFrameName}>{name}</span> : null}
					<Skeleton shape="text" delay={false} className={docProgramLoadingLine} />
					<Skeleton shape="text" delay={false} className={docProgramLoadingLineShort} />
				</>
			) : null}
		</div>
	);
}
