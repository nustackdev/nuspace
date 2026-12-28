// The root: open the socket and draw the shell.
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
import { shellRoot } from "./design";

export function App() {
	useNuspaceConnection();

	return (
		<TooltipProvider delayDuration={800} skipDelayDuration={300}>
			<NodeView path={NAV} />
			<div className={shellRoot} />
			<Toaster />
		</TooltipProvider>
	);
}
