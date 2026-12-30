// Solo: one Cell fills the stage. It has nothing to close, as the stage always
// shows something. What is dropped beside it makes a desk of the two. What the
// tray covers at its right is the Page's to keep clear of.

import { paramsOf } from "../core/router";
import { stageFill } from "../design";
import { dragSource } from "../drag/payload";
import type { Shown } from "../stage/aim";
import { DropRegion } from "../stage/DropRegion";
import { Viewer } from "../viewer/Viewer";

export function Solo({ route }: { route: Extract<Shown, { kind: "solo" }> }) {
	const { cell } = route;
	const drag = dragSource(() => ({ kind: "link", link: { cell, params: paramsOf(cell) } }));
	return (
		<DropRegion shown={route}>
			<div className={stageFill}>
				<Viewer key={cell} cell={cell} header drag={drag} />
			</div>
		</DropRegion>
	);
}
