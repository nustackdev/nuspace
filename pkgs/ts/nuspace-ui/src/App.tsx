// The root: open the socket and draw the
// shell, with the keyboard shortcuts sheet and the toasts beside it.
//
// The socket is opened here and nowhere else. What it is doing is read through
// `useConnectionStatus` by whoever draws it, so a reconnect never re-renders
// the shell. Softstone gets the History of the tree as its router, so the page
// has one writer of its history.

import { historyNavigation } from "@nustackdev/nu-ui";
import "@nustackdev/nu-ui/nodes";
import { NavigationProvider, Toaster, TooltipProvider } from "@softstone/ui";
import { useNuspaceConnection } from "./core/connection";
import { KeysDialog } from "./shell/KeysDialog";
import { Shell } from "./shell/Shell";
import "./cell/Cell";
import "./page/PageRun";

export function App() {
	useNuspaceConnection();

	return (
		<NavigationProvider value={historyNavigation}>
			<TooltipProvider delayDuration={800} skipDelayDuration={300}>
				<Shell />
				<KeysDialog />
				<Toaster />
			</TooltipProvider>
		</NavigationProvider>
	);
}
