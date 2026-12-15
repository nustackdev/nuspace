// The desktop root (./shells.ts picks it): open the socket and draw the
// shell, and beside it the one confirm dialog, the plane dialog and the
// keyboard shortcuts sheet.
//
// The shell draws at once, before the tree lands: its sidebar and viewer stand
// in as skeletons until their nodes arrive (see ./shell/Shell.tsx), so the
// window has its layout from the first frame.
//
// The socket is opened here and nowhere else. What it is doing is read through
// `useConnectionStatus` by whoever draws it, so a reconnect never re-renders
// the shell. A frame for the cell ui of a closed plane is refused at the
// socket (see ./slot/stage.ts).

import { TooltipProvider } from "@nustackdev/ui-kit";
import { useNuspaceConnection } from "./core/connection";
import { heardFrame } from "./plane/base/ref";
import { admits } from "./slot/stage";
// The node types this shell draws, before the socket opens (./refs/desktop.ts).
import "./refs/desktop";
import { PlaneDialog } from "./menu/PlaneDialog";
import { ConfirmDialog } from "./shell/ConfirmDialog";
import { KeysDialog } from "./shell/KeysDialog";
import { Shell } from "./shell/Shell";

export function App() {
	useNuspaceConnection(admits, heardFrame);

	return (
		<TooltipProvider delayDuration={800} skipDelayDuration={300}>
			<Shell />
			<ConfirmDialog />
			<PlaneDialog />
			<KeysDialog />
		</TooltipProvider>
	);
}
