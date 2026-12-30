// The root: open the socket and draw the
// shell, with the keyboard shortcuts sheet and the toasts beside it.
//
// The socket is opened here and nowhere else. What it is doing is read through
// `useConnectionStatus` by whoever draws it, so a reconnect never re-renders
// the shell.

import { Toaster, TooltipProvider } from "@nustackdev/ui-kit";
import { useNuspaceConnection } from "./core/connection";
import { KeysDialog } from "./shell/KeysDialog";
import { Shell } from "./shell/Shell";
import "./cell/Cell";
import "./page/PageRun";

export function App() {
	useNuspaceConnection();

	return (
		<TooltipProvider delayDuration={800} skipDelayDuration={300}>
			<Shell />
			<KeysDialog />
			<Toaster />
		</TooltipProvider>
	);
}
