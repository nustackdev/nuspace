// The cells a plane shows, as its editor walks them: one record per shown
// id, in order. The prog says which ids; the device says what each is,
// through the space store (../../space/store.ts), which the CellFrames' shown
// list feeds (../../cellframe/shown.ts).
//
// A record holds the id and reads the rest (row, status) off the store when
// it is read, so the editor reads a cell's facts at event time and never
// renders for them. The list moves only when the ids do: a write about one
// cell wakes that cell's frame (../../cellframe/CellFrame.tsx), never the plane.
// An id whose node has not landed reads as an empty cell (no source, never
// said whether it draws).

import { shallowEqual, useNodeSelect } from "@nustackdev/ui-kit";
import { useMemo, useRef } from "react";
import { nodePath, spaceNode, spaceStatus, statusPath } from "../../space/store";
import type { SpaceNode } from "../../space/types";
import { type Cell, type CellStatus, isBad } from "./types";

const NO_CLASSES: string[] = [];

/** Cell `id` in slot `slot`, each field read off the store when it is read. */
function liveCell(slot: string, id: string): Cell {
	// The classes it last had: a row let go keeps the cell's sugar until it leaves.
	let classes = NO_CLASSES;
	return {
		id,
		get name() {
			return spaceNode(id)?.name ?? "";
		},
		get source() {
			return spaceNode(id)?.source ?? "";
		},
		get draws() {
			return spaceNode(id)?.draws ?? null;
		},
		get classes() {
			classes = spaceNode(id)?.classes ?? classes;
			return classes;
		},
		get status() {
			return spaceStatus(slot, id) ?? { cell_id: id, state: "idle" as const, error: null };
		},
	};
}

/** The cells `ids` in slot `slot`, in order. A new list only when the ids move; each id keeps its record. */
export function usePlaneCells(slot: string, ids: readonly string[]): Cell[] {
	const kept = useRef<{ slot: string; byId: Map<string, Cell> }>({ slot, byId: new Map() });
	const key = ids.join("\0");
	// biome-ignore lint/correctness/useExhaustiveDependencies: the ids are compared by value.
	return useMemo(() => {
		const was = kept.current.slot === slot ? kept.current.byId : new Map<string, Cell>();
		const byId = new Map<string, Cell>();
		const cells = ids.map((id) => {
			const cell = was.get(id) ?? liveCell(slot, id);
			byId.set(id, cell);
			return cell;
		});
		kept.current = { slot, byId };
		return cells;
	}, [key, slot]);
}

/** Whether a cell will never draw a markdown editor: it says it draws nothing, or its program died or stopped. */
export function cellOver(cell: Pick<Cell, "draws" | "status">): boolean {
	const { state } = cell.status;
	return cell.draws === false || isBad(state) || state === "stopped";
}

/**
 * Cell `id`'s own facts the plane's frame for it needs: whether it is over
 * (`cellOver`) and whether its status holds an error. Re-renders only when
 * one of the two moves.
 */
export function useCellFacts(slot: string, id: string): { over: boolean; failed: boolean } {
	const silent = useNodeSelect(
		nodePath(id),
		(n) => (n?.props.node as SpaceNode | undefined)?.draws === false,
	);
	const said = useNodeSelect(
		statusPath(slot, id),
		(n) => {
			const status = n?.props.status as CellStatus | undefined;
			return { over: !!status && cellOver({ draws: null, status }), failed: !!status?.error };
		},
		"node",
		shallowEqual,
	);
	const over = silent || said.over;
	return useMemo(() => ({ over, failed: said.failed }), [over, said.failed]);
}
