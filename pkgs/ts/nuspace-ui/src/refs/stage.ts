// ViewerRef: the node type the stage is mounted as. Mirrors
// `nuspace/web/viewer`; the wire type keeps its name (the server sends it).
// The component is ../stage/Stage.tsx.
//
// No write handler: the stage node is written once, at boot, with the `/`
// menu, and everything a pane shows lands on the pane's own node (./pane.ts).

import type { NodeEntry } from "@nustackdev/ui-kit";
import { Stage } from "../stage/Stage";

export const ViewerRef: NodeEntry = { component: Stage };
