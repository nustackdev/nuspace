// All Pages of the space, for whoever picks one. They are asked for as the pick
// opens, some at a time, and nothing keeps them up to date.

import { useCallback, useEffect, useRef, useState } from "react";
import { askToken } from "./answers";
import {
	emitCells,
	type ListedPage,
	PAGES_LISTED,
	type PagesListed,
	register,
	TYPES,
} from "./wire";

/** Who waits for the next ones, by the token of the ask. */
const waiting = new Map<string, (answer: PagesListed) => void>();

register(TYPES.cells, {
	handlers: {
		[PAGES_LISTED]: (_ctx, payload) => {
			const answer = payload as PagesListed;
			waiting.get(answer.token)?.(answer);
			waiting.delete(answer.token);
		},
	},
});

/** The Pages that `cell` can go to, null for none that asks: null until the first are there. `more` asks for the next, null when there are none. */
export function usePages(cell: string | null): {
	pages: ListedPage[] | null;
	more: (() => void) | null;
} {
	const [pages, setPages] = useState<ListedPage[] | null>(null);
	const [after, setAfter] = useState("");
	const asked = useRef("");
	const ask = useCallback((cell: string, after: string) => {
		waiting.delete(asked.current);
		asked.current = askToken();
		waiting.set(asked.current, (answer) => {
			setPages((was) => [...(was ?? []), ...answer.pages]);
			setAfter(answer.after);
		});
		emitCells("pages.list", { token: asked.current, cell, after });
	}, []);
	useEffect(() => {
		if (cell === null) return;
		ask(cell, "");
		return () => {
			waiting.delete(asked.current);
			setPages(null);
			setAfter("");
		};
	}, [cell, ask]);
	return { pages, more: cell && after ? () => ask(cell, after) : null };
}
