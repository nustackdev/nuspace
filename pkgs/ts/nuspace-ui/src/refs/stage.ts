// ViewerRef: the node type the stage is mounted as. Mirrors
// `nuspace/web/ui/viewer`; the wire type keeps its name (the server sends it).
// The component is ../stage/Stage.tsx.
//
// Its one write handler hears the answer to a path url's ask (`set_resolved`,
// ../core/paths.ts); the node is otherwise written once, at boot, with the
// `/` menu, and everything a pane shows lands on the pane's own node
// (./pane.ts).

import type { NodeEntry } from "@nustackdev/ui-kit";
import { applyViewerWrite } from "../core/paths";
import { Stage } from "../stage/Stage";

export const ViewerRef: NodeEntry = {
	component: Stage,
	handlers: { write: (ctx, payload) => ctx.update((props) => applyViewerWrite(props, payload)) },
};
