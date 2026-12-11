// The viewer slot: what renders a plane in a pane. Pane > viewer > plane >
// layout.
//
// Two viewers by design: the web viewer (./WebViewer.tsx) for planes with
// UI, and the inspector (./Inspector.tsx) for planes without, a read-only
// look at the plane's info, its prog and its cells that runs nothing. The server picks by what
// the plane's node draws (`Node.fabrics`) and says which in the pane's head
// (`viewer`); `viewerFor` is the one place that reads it.
//
// A viewer gets the plane as its pane read it and the pane's node path, and
// sends every op through the pane's `notify`. It draws the plane's body;
// the pane around it owns the header (where the plane is named), the
// scroller, the absent and loading states.

import type { Path } from "@nustackdev/ui-core";
import type { RefObject } from "react";
import type { PlaneHandle } from "../plane/api";
import type { Notify } from "../plane/ops";
import type { ActivePlane, CellSpec, ViewerKind } from "../plane/types";
import { Inspector } from "./Inspector";
import { WebViewer } from "./WebViewer";

/** The viewers a pane can hold. */
export type { ViewerKind };

/** What a viewer gets from its pane. */
export type ViewerProps = {
	/** The stage (the ViewerRef node): every cell's ui hangs under it. */
	stagePath: Path;
	/** The pane's own node. */
	panePath: Path;
	plane: ActivePlane;
	cellSpecs: CellSpec[];
	/** Every op, on the pane's own node. */
	notify: Notify;
	/** Filled in by the viewer: a press anywhere in the pane can start a box selection. */
	handleRef: RefObject<PlaneHandle | null>;
	focused: boolean;
};

/** Which viewer draws `plane`: what its head says, the web viewer when it says nothing. */
export function viewerFor(plane: ActivePlane): ViewerKind {
	return plane.viewer ?? "web";
}

export function Viewer(props: ViewerProps) {
	switch (viewerFor(props.plane)) {
		case "inspector":
			return <Inspector panePath={props.panePath} plane={props.plane} />;
		case "web":
			return <WebViewer {...props} />;
	}
}
