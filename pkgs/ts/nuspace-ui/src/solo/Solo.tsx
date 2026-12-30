// Solo: one Cell fills the stage. It has nothing to close, as the stage always
// shows something. What is dropped beside it makes a desk of the two.

import { paramsOf } from "../core/router";
import { dragSource } from "../drag/payload";
import type { Shown } from "../stage/aim";
import { DropRegion } from "../stage/DropRegion";
import { Viewer } from "../viewer/Viewer";

export function Solo({ route }: { route: Extract<Shown, { kind: "solo" }> }) {
	const { cell } = route;
	const drag = dragSource(() => ({ kind: "link", link: { cell, params: paramsOf(cell) } }));
	return (
		<DropRegion shown={route}>
			<Viewer key={cell} cell={cell} header drag={drag} />
		</DropRegion>
	);
}
