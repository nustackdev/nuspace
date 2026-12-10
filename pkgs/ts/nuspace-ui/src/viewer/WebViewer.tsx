// The web viewer: a plane with UI, drawn through the web driver. Its cells,
// in the plane's layout (../plane/Plane.tsx), and nothing over them: the
// pane's header names the plane, and renames it and changes its icon there
// (../pane/Pane.tsx). Up from the top cell there is nowhere further to go,
// so the plane keeps the keyboard.

import { Plane } from "../plane/Plane";
import type { ViewerProps } from "./Viewer";

export function WebViewer({
	stagePath,
	panePath,
	plane,
	cellSpecs,
	notify,
	handleRef,
	focused,
}: ViewerProps) {
	return (
		<Plane
			stagePath={stagePath}
			panePath={panePath}
			plane={plane}
			cellSpecs={cellSpecs}
			editable={plane.meta.editable}
			width={plane.meta.width}
			notify={notify}
			handleRef={handleRef}
			focused={focused}
		/>
	);
}
