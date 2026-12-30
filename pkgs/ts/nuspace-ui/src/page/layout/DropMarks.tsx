// Where a drag would drop on one Block, drawn over its box: a line above or
// under it, or a bar beside it with what a drop there makes (./drag.ts).

import { Badge } from "@nustackdev/ui-kit";
import { docDropBelow, docDropIndicator, docDropSide, docDropSideHint } from "../../design";
import type { Mark } from "./drag";

export function DropMarks({ mark }: { mark: Mark | null }) {
	if (mark?.kind === "above") return <span className={`${docDropIndicator} top-0`} />;
	if (mark?.kind === "below") return <span className={docDropBelow} />;
	if (mark?.kind === "left" || mark?.kind === "right") {
		return (
			<>
				<span className={docDropSide(mark.kind)} />
				<Badge className={docDropSideHint(mark.kind)}>{mark.hint}</Badge>
			</>
		);
	}
	return null;
}
