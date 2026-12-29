// The Cell that fills the stage, put together for whoever draws a part of it:
// the stage, the rail, the title of the window.
//
// `solo` says which one it is, and the place it has how it is drawn: a PageRun
// when it runs, else a node of its own in `cells`. The place comes later than
// `solo`, and goes on a restart or when the Cell changes what it is. Until it
// is there the look is what the lists have for that Cell.

import type { Path } from "@nustackdev/ui-core";
import {
	nodeAt,
	useEnumProp,
	useExists,
	useListProp,
	useNodeSelect,
	useProp,
	useStringProp,
} from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { useRuns } from "./runs";
import {
	CELLS,
	type Crumb,
	cellProp,
	type Look,
	nameOf,
	PAGES,
	ROWS,
	type RunState,
	SOLO,
} from "./wire";

const NOWHERE: Path = ["\0"];

const STATES: readonly RunState[] = ["going", "ok", "failed"];

export type SoloCell = Look & {
	/** Nothing is known yet: the window is starting, or the socket came back. */
	booting: boolean;
	/** The Cell, "" for none. */
	cell: string;
	/** The address that leads nowhere, "" for none. Goes before `cell`. */
	missing: string;
	/** Its place, null while it has none. */
	path: Path | null;
	/** Whether there is something in its place: of a Page, its rows. */
	drawn: boolean;
	state: RunState;
	error: string;
	/** The Cells above it, top first. */
	trail: Crumb[];
};

export function useSolo(): SoloCell {
	const booting = useNodeSelect(SOLO, (n) => n?.props.cell == null && n?.props.missing == null);
	const cell = useStringProp(SOLO, "cell");
	const missing = useStringProp(SOLO, "missing");
	const run = useRuns(PAGES).get(cell);
	const itself = useExists([...CELLS, cell]);
	const path = useMemo(() => {
		if (run !== undefined) return [...PAGES, run];
		return itself ? [...CELLS, cell] : null;
	}, [run, itself, cell]);
	const at = path ?? NOWHERE;
	const rows = useNodeSelect(at, (n) => Array.isArray(n?.props[ROWS]));
	const listed = useProp<Look | null>(CELLS, cellProp(cell), null);
	const name = useStringProp(at, "name", listed?.name);
	return {
		booting,
		cell,
		missing,
		path,
		drawn: run === undefined ? itself : rows,
		state: useEnumProp(at, "state", STATES, "going"),
		error: useStringProp(at, "error"),
		name: nameOf(cell, name),
		icon: useStringProp(at, "icon", listed?.icon),
		kind: useStringProp(at, "kind", listed?.kind),
		spec: useStringProp(at, "spec", listed?.spec),
		trail: useListProp<Crumb>(at, "trail"),
	};
}

/** The Cell on the stage now, "" for none. Not a hook: for a handler. */
export function soloCell(): string {
	return String(nodeAt(SOLO)?.props.cell ?? "");
}

/** The same when it runs as a Page, else "". */
export function soloPage(): string {
	const cell = soloCell();
	const runs = nodeAt(PAGES)?.children.values() ?? [];
	return [...runs].some((run) => run.props.cell === cell) ? cell : "";
}
