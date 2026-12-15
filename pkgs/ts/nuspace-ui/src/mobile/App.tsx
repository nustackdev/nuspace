// The mobile root (../shells.ts picks it on a touch device): open the socket
// and draw the mobile shell, and beside it the one confirm dialog and the
// plane dialog, which the kit draws as bottom sheets. Same lower layer as
// desktop's ../App.tsx: the connection, the router, the desk and pane state,
// the refs. No keyboard shortcuts sheet: a phone has no keys.
//
// No trays either: the phone shows none, so it keeps none. Any this device
// stored before are dropped as it starts, so no plane counts as in a tray.

import { TooltipProvider } from "@nustackdev/ui-kit";
import { useEffect } from "react";
import { useNuspaceConnection } from "../core/connection";
// The stored theme, painted before the first frame. Desktop paints it from
// its sidebar footer; the phone has no footer.
import "../core/theme";
import { PlaneDialog } from "../menu/PlaneDialog";
import { heardFrame } from "../plane/base/ref";
import { ConfirmDialog } from "../shell/ConfirmDialog";
import { admits } from "../slot/stage";
import { clearTrays } from "../tray/store";
// The node types this shell draws, before the socket opens (./refs.ts).
import "./refs";
import { MobileShell } from "./Shell";

export function MobileApp() {
	useNuspaceConnection(admits, heardFrame);
	useEffect(clearTrays, []);

	return (
		<TooltipProvider delayDuration={800} skipDelayDuration={300}>
			<MobileShell />
			<ConfirmDialog />
			<PlaneDialog />
		</TooltipProvider>
	);
}
