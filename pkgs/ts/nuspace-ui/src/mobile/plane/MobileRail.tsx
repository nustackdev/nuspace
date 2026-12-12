// A side rail on the phone: the left or right area of the plane's layout,
// not folded into the body. A small tab at the screen's edge (‹ / ›) opens
// it as a drawer over the body, the kit sheet's drawer: a tap outside or a
// swipe toward its edge closes it. Its cells are the plane's (`children`),
// drawn as the body's are.

import {
	IconButton,
	Sheet,
	SheetContent,
	SheetDescription,
	SheetTitle,
	SheetTrigger,
} from "@nustackdev/ui-kit";
import { ChevronLeft, ChevronRight } from "lucide-react";
import type * as React from "react";
import { useState } from "react";
import { mobileRailBody, mobileRailHead, mobileRailTab } from "../../design";
import type { RailSide } from "../../plane/layout/rails";

/** What a rail's drawer is called, and its tab says it opens. */
const RAIL_TITLE: Record<RailSide, string> = { left: "Left rail", right: "Right rail" };

/** How wide a drawer opens, px: never wider than leaves some of the screen to tap. */
const DRAWER_WIDTH = 320;

export function MobileRail({ side, children }: { side: RailSide; children: React.ReactNode }) {
	const [open, setOpen] = useState(false);
	const title = RAIL_TITLE[side];
	return (
		<Sheet variant="drawer" open={open} onOpenChange={setOpen}>
			<SheetTrigger asChild>
				<IconButton
					variant="ghost"
					size="sm"
					aria-label={`Open the ${title.toLowerCase()}`}
					className={mobileRailTab(side)}
					data-rail-tab={side}
				>
					{side === "left" ? <ChevronRight /> : <ChevronLeft />}
				</IconButton>
			</SheetTrigger>
			<SheetContent side={side} width={DRAWER_WIDTH} showClose={false} data-rail-drawer={side}>
				<SheetTitle className={mobileRailHead}>{title}</SheetTitle>
				<SheetDescription className="sr-only">
					Swipe it away, or tap outside, to close.
				</SheetDescription>
				<div className={mobileRailBody}>{children}</div>
			</SheetContent>
		</Sheet>
	);
}
