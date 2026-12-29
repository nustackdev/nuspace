// The root: open the socket and draw the
// shell, with the keyboard shortcuts sheet and the toasts beside it.
//
// The socket is opened here and nowhere else. What it is doing is read through
// `useConnectionStatus` by whoever draws it, so a reconnect never re-renders
// the shell.
//
// `nav` draws nothing, but it tells the server where the page is only while it
// is mounted.

import { NodeView, Toaster, TooltipProvider } from "@nustackdev/ui-kit";
import { useNuspaceConnection } from "./core/connection";
import { NAV } from "./core/wire";
import { KeysDialog } from "./shell/KeysDialog";
import { Shell } from "./shell/Shell";
import "./cell/Cell";
import "./page/PageRun";

export function App() {
	useNuspaceConnection();

	return (
		<TooltipProvider delayDuration={800} skipDelayDuration={300}>
			<NodeView path={NAV} />
			<Shell />
			<KeysDialog />
			<Toaster />
		</TooltipProvider>
	);
}
