// Who waits for what the server made.
//
// The browser never makes an id. An add goes with a throwaway token, and the
// command that answers it brings the id of the new Cell, or why there is none.
// Whoever adds waits under its token, and does then what needs the id: open
// the Page, put the caret in the Block. An error is told in a toast here, so
// who waits only has to clean up.

import type { NodeHandler } from "@nustackdev/ui-core";
import { toast } from "@nustackdev/ui-kit";
import type { BlockAdded, PageAdded, Refused } from "./wire";

/** What an add made: the id of the Cell, "" when it failed. */
type Then = (id: string) => void;

const waiting = new Map<string, Then>();

let count = 0;

/** A name for one ask, by which its answer is known. */
export function askToken(): string {
	return `t${++count}-${Math.random().toString(36).slice(2, 10)}`;
}

/** A token for one add, with `then` called once when it is answered. Ask for it before the event goes out. */
export function awaitAdded(then: Then): string {
	const token = askToken();
	waiting.set(token, then);
	return token;
}

/** The handler of the command `refused`: something the person asked for was not done. */
export const refused: NodeHandler = (_ctx, payload) => {
	const { error } = payload as Refused;
	toast({ tone: "danger", title: "Could not do it", description: error });
};

/** The handler of the commands `page.added` and `membership.added`. */
export const added: NodeHandler = (_ctx, payload) => {
	const answer = payload as PageAdded | BlockAdded;
	const then = waiting.get(answer.token);
	waiting.delete(answer.token);
	if (answer.error) toast({ tone: "danger", title: "Could not add", description: answer.error });
	then?.("page" in answer ? answer.page : answer.block);
};
