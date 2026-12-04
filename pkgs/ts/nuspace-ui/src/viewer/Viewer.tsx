// The viewer slot: what renders a plane in a pane. Pane > viewer > plane >
// layout.
//
// Two viewers by design: the web viewer (./WebViewer.tsx) for planes with
// UI, and the inspector for planes without, a read-only look at the plane's
// info, its prog and its cells that runs nothing. Only the web viewer exists
// yet; `viewerFor` is the one place that picks, by what the plane's node
// says it draws (`Node.fabrics`), once the pane's node carries it.
//
// A viewer gets the plane as its pane read it and the pane's node path, and
// sends every op through the pane's `notify`. It draws the plane's own
// title block and body; the pane around it owns the header, the scroller,
// the absent and loading states.

import type { Path } from "@nustackdev/ui-core";
import type { RefObject } from "react";
import type { PlaneHandle } from "../plane/api";
import type { Notify } from "../plane/ops";
import type { ActivePlane, CellSpec } from "../plane/types";
import { WebViewer } from "./WebViewer";

/** The viewers a pane can hold. */
export type ViewerKind = "web";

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

/** Which viewer draws `plane`. Always the web viewer until the inspector lands. */
export function viewerFor(_plane: ActivePlane): ViewerKind {
	return "web";
}

export function Viewer(props: ViewerProps) {
	switch (viewerFor(props.plane)) {
		case "web":
			return <WebViewer {...props} />;
	}
}
