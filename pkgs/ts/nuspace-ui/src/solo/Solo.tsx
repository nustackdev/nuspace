// The stage: one Page fills it, or why there is none.
//
// The PageRun of the Page (../page/PageRun.tsx) draws its Blocks. Here is the
// pane around it, its header, its scroller, and what stands in while it can't
// be drawn: the skeleton until its Run has drawn its rows, the error once it
// failed.

import { NodeView, ScrollArea } from "@nustackdev/ui-kit";
import { type SoloPage, useSolo } from "../core/solo";
import { paneBody, paneBodyScroll, paneBodyViewport, shellPane } from "../design";
import { Booting, Failed, Missing, NoPages } from "./Fallback";
import { PageHeader } from "./PageHeader";
import { PageSkeleton } from "./PageSkeleton";

export function Solo() {
	const solo = useSolo();
	const open = solo.page !== "" && !solo.missing;
	return (
		<section className={shellPane} aria-label={open ? solo.name : undefined}>
			{open ? <PageHeader solo={solo} /> : null}
			{/* By Page: another one starts at its top. */}
			<ScrollArea key={solo.page} className={paneBodyScroll} viewportClassName={paneBodyViewport}>
				<div className={paneBody}>
					<Body {...solo} />
				</div>
			</ScrollArea>
		</section>
	);
}

function Body({ booting, missing, page, path, state, error, drawn }: SoloPage) {
	if (booting) return <Booting />;
	if (missing) return <Missing />;
	if (!page) return <NoPages />;
	if (state === "failed") return <Failed page={page} error={error} />;
	if (!path || (state === "going" && !drawn)) return <PageSkeleton />;
	return <NodeView path={path} />;
}
