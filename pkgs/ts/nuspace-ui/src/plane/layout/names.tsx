// What the layout's areas are called and drawn as wherever a person picks
// one: a drop zone's label (./Zones.tsx) and "Move to" in a cell's menu, on
// desktop (../cell/Gutter.tsx) and on the phone (../../mobile/plane/CellSheet.tsx).

import { PanelBottom, PanelLeft, PanelRight, PanelTop, Square } from "lucide-react";
import type * as React from "react";
import type { Area } from "../types";

export const AREA_LABEL: Record<Area, string> = {
	top: "Top",
	left: "Left",
	body: "Body",
	right: "Right",
	bottom: "Bottom",
};

export const AREA_ICON: Record<Area, React.ReactNode> = {
	top: <PanelTop aria-hidden="true" />,
	bottom: <PanelBottom aria-hidden="true" />,
	left: <PanelLeft aria-hidden="true" />,
	right: <PanelRight aria-hidden="true" />,
	body: <Square aria-hidden="true" />,
};

/** The areas "Move to" offers, in its order: the one the cell is in is left out. */
export const MOVE_AREAS: readonly Area[] = ["top", "bottom", "left", "right", "body"];
