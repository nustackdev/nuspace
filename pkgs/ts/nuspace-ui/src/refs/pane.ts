// PaneRef: one open pane, at `<viewer>/panes/<pane id>`. Mirrors
// `nuspace/web/ui/viewer/ref.py` `PaneRef`. The write body is ../pane/state.ts.
//
// Draws nothing through the tree: the stage (../stage/Stage.tsx) puts each pane
// where its layout says, and the pane (../pane/Pane.tsx) reads this node by
// its path. A node of this type only holds what the pane shows.

import type { NodeEntry } from "@nustackdev/ui-kit";
import { applyPaneWrite } from "../pane/state";

export const PaneRef: NodeEntry = {
	component: () => null,
	handlers: { write: (ctx, payload) => ctx.update((props) => applyPaneWrite(props, payload)) },
};
