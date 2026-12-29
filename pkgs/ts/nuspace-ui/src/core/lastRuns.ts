// How the last Run of each Cell does, wherever that Cell shows.
//
// The server tells of each Run that begins or ends, and of what there was as a
// Cell comes into a list. The two may cross on the way, so what is kept is the
// newer one, by when it began and ended. Also for a Cell that shows nowhere: a
// list that comes later may bring something older.
//
// Each is a node of its own under `runs`, so one Run draws one Cell again.

import type { NodeHandler } from "@nustackdev/ui-core";
import { tree, useNodeSelect } from "@nustackdev/ui-kit";
import { type LastRun, RUNS, RUNS_RAN, type RunsRan, register, TYPES } from "./wire";

/** Whether `run` says nothing that `held` doesn't know already, or knows better. */
function older(run: LastRun, held: LastRun): boolean {
	return run.began < held.began || (run.began === held.began && held.ended !== null);
}

const ran: NodeHandler = (_ctx, payload) => {
	for (const { cell, ...run } of (payload as RunsRan).runs) {
		const held = tree.getIn([...RUNS, cell])?.props as LastRun | undefined;
		if (!held || !older(run, held)) tree.write([[RUNS[0]], [cell]], run);
	}
};

register(TYPES.runs, { handlers: { [RUNS_RAN]: ran } });

/** The last Run of a Cell, null when it never ran. */
export function useLastRun(cell: string): LastRun | null {
	return useNodeSelect([...RUNS, cell], (n) => (n?.props as LastRun | undefined) ?? null);
}

const time = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "medium" });

/** A Run in words: how it does, and since when. */
export function inWords({ state, began, ended }: LastRun): string {
	const at = time.format(new Date((ended ?? began) * 1000));
	switch (state) {
		case "going":
			return `Running since ${at}`;
		case "failed":
			return `Failed at ${at}`;
		case "cancelled":
			return `Stopped at ${at}`;
		default:
			return `Ended at ${at}`;
	}
}
