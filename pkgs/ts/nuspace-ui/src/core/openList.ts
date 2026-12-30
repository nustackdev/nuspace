// The open list: all that this window shows, `{cell, params}` for each Cell,
// each once: the stage first, then the open windows of the tray. The server has
// exactly that open, and doesn't know where on the screen it is. It gets the
// whole list, once it listens and whenever it is another one. A Cell that only
// goes from one place to another sends nothing.

import { useNodeSelect } from "@nustackdev/ui-kit";
import { useEffect, useRef } from "react";
import { openWindows, trayLink, useTrays } from "../tray/store";
import { linksOf, useRoute } from "./router";
import { emitViewers, type Link, VIEWERS } from "./wire";

/**
 * Whether the server hears what this window says. Not while the window starts,
 * nor when the socket is back and the new session has said nothing yet.
 */
export function useListening(): boolean {
	return useNodeSelect(VIEWERS, (n) => Array.isArray(n?.props.missing));
}

/** Say what is open. While the stage isn't known, what is open stays. Mount it once. */
export function useOpenList(): void {
	const listening = useListening();
	const route = useRoute();
	const windows = openWindows(useTrays()).map(trayLink);
	const cells: Link[] | null = route.kind === "pending" ? null : [...linksOf(route), ...windows];
	// The same whatever the order, and whatever the order of the params.
	const list = JSON.stringify(
		cells?.map(({ cell, params }) => [cell, Object.entries(params).sort()]).sort(),
	);
	/** What this session has heard last. */
	const said = useRef<string | undefined>(undefined);
	// biome-ignore lint/correctness/useExhaustiveDependencies: `list` says when it is another one.
	useEffect(() => {
		if (!listening) said.current = undefined;
		else if (cells && said.current !== list) {
			said.current = list;
			emitViewers("viewers.open", { cells });
		}
	}, [listening, list]);
}
