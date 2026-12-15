// The cells a plane shows, as its editor walks them: one record per shown
// id, in order. The prog says which ids; the device says what each is,
// through the space store's rows (../../space/store.ts): its entry in this
// plane, its node, its source and its exec in the slot's run.
//
// A record holds the id and reads the rest off the store when it is read,
// so the editor reads a cell's facts at event time and never renders for
// them, and asks for none of them: a row is there while something that
// draws it holds it (the cell's menu, its editor, a frame waiting on its
// node, a cell the caret works in: ./Plane.tsx). The list moves only when
// the ids do. An id whose rows are not held reads as an empty cell (no
// source, never said whether it draws, idle).

import { shallowEqual, useNodeSelect } from "@nustackdev/ui-kit";
import { useMemo, useRef } from "react";
import { cellKey, readRow, rowPath, runKey } from "../../space/store";
import { type RunRow, statusOf } from "../../space/types";
import { type Cell, isBad } from "./types";

const NO_CLASSES: string[] = [];

/** Cell `id` of `plane` in the run `run()` reads, each field read off the store when it is read. */
function liveCell(plane: string, run: () => string, id: string): Cell {
	// The classes it last had: a row let go keeps the cell's sugar until it leaves.
	let classes = NO_CLASSES;
	return {
		id,
		get name() {
			return readRow("entries", cellKey(plane, id))?.name ?? "";
		},
		get source() {
			return readRow("sources", id)?.source ?? "";
		},
		get draws() {
			return readRow("nodes", id)?.draws ?? null;
		},
		get classes() {
			classes = readRow("nodes", id)?.classes ?? classes;
			return classes;
		},
		get status() {
			return statusOf(id, readRow("runs", runKey(run(), id)));
		},
	};
}

/**
 * The cells `ids` of `plane` in slot `slot`, in order, their status read in
 * the run `run()` says. A new list only when the ids move; each id keeps its
 * record.
 */
export function usePlaneCells(
	slot: string,
	plane: string,
	run: () => string,
	ids: readonly string[],
): Cell[] {
	const kept = useRef<{ slot: string; byId: Map<string, Cell> }>({ slot, byId: new Map() });
	const runOf = useRef(run);
	runOf.current = run;
	const key = ids.join("\0");
	// biome-ignore lint/correctness/useExhaustiveDependencies: the ids are compared by value.
	return useMemo(() => {
		const was = kept.current.slot === slot ? kept.current.byId : new Map<string, Cell>();
		const byId = new Map<string, Cell>();
		const cells = ids.map((id) => {
			const cell = was.get(id) ?? liveCell(plane, () => runOf.current(), id);
			byId.set(id, cell);
			return cell;
		});
		kept.current = { slot, byId };
		return cells;
	}, [key, slot, plane]);
}

/** Whether a cell will never draw a markdown editor: it says it draws nothing, or its program died or stopped. */
export function cellOver(cell: Pick<Cell, "draws" | "status">): boolean {
	const { state } = cell.status;
	return cell.draws === false || isBad(state) || state === "stopped";
}

/**
 * Cell `id`'s own facts the plane's frame for it needs: whether it is over
 * (`cellOver`) and whether its exec in run `run` holds an error. Read off
 * what is held, asking for nothing. Re-renders only when one of the two
 * moves.
 */
export function useCellFacts(run: string, id: string): { over: boolean; failed: boolean } {
	const silent = useNodeSelect(
		rowPath("nodes", id),
		(n) => (n?.props.row as { draws?: unknown } | undefined)?.draws === false,
	);
	const said = useNodeSelect(
		rowPath("runs", runKey(run, id) || "\0"),
		(n) => {
			const row = n?.props.row as RunRow | undefined;
			if (!row) return NOTHING;
			const status = statusOf(id, row);
			return { over: cellOver({ draws: null, status }), failed: !!status.error };
		},
		"node",
		shallowEqual,
	);
	const over = silent || said.over;
	return useMemo(() => ({ over, failed: said.failed }), [over, said.failed]);
}

const NOTHING = { over: false, failed: false };
