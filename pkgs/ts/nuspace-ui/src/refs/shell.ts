// ShellRef: the node type the stage is mounted as. Mirrors
// `nuspace/web/refs/shell.py`. The component is ../stage/Stage.tsx.
//
// Its one write handler hears the answer to a path url's ask (`set_resolved`,
// ../core/paths.ts); the node is otherwise written once, at boot, with the
// `/` menu. Each slot is its own Slot node under it (./register.ts), and what
// a slot draws hangs under its `ui` (../slot/address.ts).

import type { NodeEntry } from "@nustackdev/ui-kit";
import { applyShellWrite } from "../core/paths";
import { Stage } from "../stage/Stage";

export const ShellRef: NodeEntry = {
	component: Stage,
	handlers: { write: (ctx, payload) => ctx.update((props) => applyShellWrite(props, payload)) },
};
