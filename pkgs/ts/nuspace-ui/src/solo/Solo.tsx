// The stage: one Cell fills it, or why there is none.
//
// It draws the place the Cell has: a PageRun (../page/PageRun.tsx) with its
// Blocks, or the Cell itself (../cell/Cell.tsx). Here is the frame around
// it, its header, its scroller, and what stands in while it can't be drawn: the
// skeleton until a Page has drawn its rows, the error once it failed.

import { NodeView, ScrollArea } from "@nustackdev/ui-kit";
import { type SoloCell, useSolo } from "../core/solo";
import { viewerBody, viewerBodyScroll, viewerBodyViewport, viewerFrame } from "../design";
import { Booting, Failed, Missing, NoPages } from "../viewer/Fallback";
import { PageSkeleton } from "../viewer/PageSkeleton";
import { ViewerHeader } from "../viewer/ViewerHeader";

export function Solo() {
	const solo = useSolo();
	const open = solo.cell !== "" && !solo.missing;
	return (
		<section className={viewerFrame} aria-label={open ? solo.name : undefined}>
			{open ? <ViewerHeader solo={solo} /> : null}
			{/* By Cell: another one starts at its top. */}
			<ScrollArea
				key={solo.cell}
				className={viewerBodyScroll}
				viewportClassName={viewerBodyViewport}
			>
				<div className={viewerBody}>
					<Body {...solo} />
				</div>
			</ScrollArea>
		</section>
	);
}

function Body({ booting, missing, cell, path, state, error, drawn }: SoloCell) {
	if (booting) return <Booting />;
	if (missing) return <Missing />;
	if (!cell) return <NoPages />;
	if (state === "failed") return <Failed page={cell} error={error} />;
	if (!path || (state === "going" && !drawn)) return <PageSkeleton />;
	return <NodeView path={path} />;
}
