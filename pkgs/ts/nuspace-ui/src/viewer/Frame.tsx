// The frame of a Viewer: its header, and what is under it on a scroller of its
// own. It also goes around what is said where there is no Cell to show.

import { ScrollArea } from "@nustackdev/ui-kit";
import type { ReactNode } from "react";
import { viewerBody, viewerBodyScroll, viewerBodyViewport, viewerFrame } from "../design";
import { VIEWER_ATTR } from "./reveal";

export function Frame({
	cell,
	label,
	header,
	children,
}: {
	/** The Cell it is of, if any: what finds it on the screen. */
	cell?: string;
	label?: string;
	header?: ReactNode;
	children: ReactNode;
}) {
	return (
		<section className={viewerFrame} aria-label={label || undefined} {...{ [VIEWER_ATTR]: cell }}>
			{header}
			<ScrollArea className={viewerBodyScroll} viewportClassName={viewerBodyViewport}>
				<div className={viewerBody}>{children}</div>
			</ScrollArea>
		</section>
	);
}
