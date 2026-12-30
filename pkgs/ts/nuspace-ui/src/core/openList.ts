// The open list: all that this window shows, `{cell, params}` for each Cell,
// each once. The server has exactly that open, and doesn't know where on the
// screen it is. It gets the whole list, once it listens and whenever it is
// another one.

import { useNodeSelect } from "@nustackdev/ui-kit";
import { useEffect } from "react";
import { linksOf, type Route, useRoute } from "./router";
import { emitViewers, type Link, VIEWERS } from "./wire";

/**
 * Whether the server hears what this window says. Not while the window starts,
 * nor when the socket is back and the new session has said nothing yet.
 */
export function useListening(): boolean {
	return useNodeSelect(VIEWERS, (n) => Array.isArray(n?.props.missing));
}

/** What the stage shows, null while that isn't known: then what is open stays. */
function onStage(route: Route): Link[] | null {
	return route.kind === "pending" ? null : linksOf(route);
}

/** The same Cells give the same list, wherever each of them is. */
function sorted(links: Link[] | null): Link[] | null {
	return links && [...links].sort((a, b) => (a.cell < b.cell ? -1 : 1));
}

/** Say what is open. Mount it once. */
export function useOpenList(): void {
	const listening = useListening();
	const list = JSON.stringify(sorted(onStage(useRoute())));
	useEffect(() => {
		const cells: Link[] | null = JSON.parse(list);
		if (listening && cells) emitViewers("viewers.open", { cells });
	}, [listening, list]);
}
