// A cell's wait, as kit `Skeleton` lines: the program's while its view is on
// the way (./Program.tsx).
//
// It never flashes on a quick load: the lines hold their fire for the kit's
// skeleton delay (`useSkeletonDelay`). The frame's box is there from the
// start, so the frame holds its room (../design/cellframe.ts
// `cellFrameUndrawn`) while the lines wait; the view's box comes with its
// lines.

import { Skeleton, useSkeletonDelay } from "@nustackdev/ui-kit";
import { docProgramLoading, docProgramLoadingLine, docProgramLoadingLineShort } from "../design";

export function CellSkeleton() {
	const shown = useSkeletonDelay();
	if (!shown) return null;
	return (
		<div className={docProgramLoading} aria-busy="true" data-view-loading="">
			<Skeleton shape="text" delay={false} className={docProgramLoadingLine} />
			<Skeleton shape="text" delay={false} className={docProgramLoadingLineShort} />
		</div>
	);
}
