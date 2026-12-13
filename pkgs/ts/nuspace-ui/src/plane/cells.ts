// The cells a plane shows, as its editor reads them: one record per shown
// id, off the space store (../space/store.ts), which the CellFrames' shown
// list feeds (../cellframe/shown.ts). The prog says which ids; the device
// says what each is. An id whose node has not landed reads as an empty cell
// (no source, never said whether it draws), so the editor walks what is
// drawn while each frame waits on its own skeleton.

import { useMemo, useRef } from "react";
import { useSpaceNodes, useSpaceStatuses } from "../space/store";
import type { Cell } from "./types";

/** The cells `ids` in slot `slot`, in order. A cell whose inputs did not move keeps its object. */
export function usePlaneCells(slot: string, ids: readonly string[]): Cell[] {
	const nodes = useSpaceNodes();
	const statuses = useSpaceStatuses(slot);
	const kept = useRef(new Map<string, Cell>());
	return useMemo(() => {
		const next = new Map<string, Cell>();
		const out = ids.map((id) => {
			const node = nodes[id];
			const status = statuses[id] ?? { cell_id: id, state: "idle" as const, error: null };
			const was = kept.current.get(id);
			const name = node?.name ?? "";
			const source = node?.source ?? "";
			const draws = node?.draws ?? null;
			const classes = node?.classes ?? was?.classes ?? [];
			const same =
				was &&
				was.name === name &&
				was.source === source &&
				was.draws === draws &&
				was.classes.length === classes.length &&
				was.classes.every((c, i) => c === classes[i]) &&
				was.status.state === status.state &&
				was.status.error === status.error;
			const cell = same ? was : { id, name, source, draws, classes, status };
			next.set(id, cell);
			return cell;
		});
		kept.current = next;
		return out;
	}, [ids, nodes, statuses]);
}
