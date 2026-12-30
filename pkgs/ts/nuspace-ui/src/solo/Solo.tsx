// Solo: one Cell fills the stage. It has nothing to close, as the stage always
// shows something.

import { Viewer } from "../viewer/Viewer";

export function Solo({ cell }: { cell: string }) {
	return <Viewer key={cell} cell={cell} header />;
}
