// The place of a Cell that is open, put together for whoever draws a part of
// it: its Viewer, the title of the window, the rail, the address.
//
// It is a PageRun when the Cell runs, else a node of its own in `cells`. It
// comes later than the Cell is asked for, and goes on a restart or when the
// Cell changes what it is. Until it is there the look is what the lists have
// for that Cell.

import type { Path, Props } from "@nustackdev/ui-core";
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
	ARRANGEMENT,
	CELLS,
	type Crumb,
	cellProp,
	LISTED,
	type Look,
	nameOf,
	PAGES,
	type RunState,
	VIEWERS,
} from "./wire";

const NOWHERE: Path = ["\0"];

const STATES: readonly RunState[] = ["going", "ok", "failed"];

export type Place = Look & {
	/** Where it is on the tree, null while it has none. */
	path: Path | null;
	/** The Cell isn't in the space. */
	missing: boolean;
	/** Whether there is something in its place. */
	drawn: boolean;
	state: RunState;
	error: string;
	/** The Cells above it, top first. */
	trail: Crumb[];
};

/** Whether a PageRun with these props shows: its rows, the first Blocks of a List, or that it has neither. */
export function hasDrawn(props: Props): boolean {
	const kind = props[ARRANGEMENT.kind];
	if (kind === "none") return true;
	return props[kind === "list" ? LISTED : ARRANGEMENT.rows] !== undefined;
}

/** The place of `cell`, "" for that of none. */
export function usePlace(cell: string): Place {
	const missing = useListProp<string>(VIEWERS, "missing").includes(cell);
	const run = useRuns(PAGES).get(cell);
	const itself = useExists([...CELLS, cell]);
	const path = useMemo(() => {
		if (run !== undefined) return [...PAGES, run];
		return itself ? [...CELLS, cell] : null;
	}, [run, itself, cell]);
	const at = path ?? NOWHERE;
	const drew = useNodeSelect(at, (n) => hasDrawn(n?.props ?? {}));
	const listed = useProp<Look | null>(CELLS, cellProp(cell), null);
	const name = useStringProp(at, "name", listed?.name);
	return {
		path,
		missing,
		drawn: run === undefined ? itself : drew,
		state: useEnumProp(at, "state", STATES, "going"),
		error: useStringProp(at, "error"),
		name: nameOf(cell, name),
		icon: useStringProp(at, "icon", listed?.icon),
		kind: useStringProp(at, "kind", listed?.kind),
		spec: useStringProp(at, "spec", listed?.spec),
		trail: useListProp<Crumb>(at, "trail"),
	};
}

/** Whether `cell` was asked for and isn't in the space. Not a hook: for a handler. */
export function isMissing(cell: string): boolean {
	const missing = nodeAt(VIEWERS)?.props.missing as string[] | undefined;
	return missing?.includes(cell) ?? false;
}

/** Whether `cell` is open and runs as a Page. Not a hook: for a handler. */
export function isOpenPage(cell: string): boolean {
	const runs = nodeAt(PAGES)?.children.values() ?? [];
	return [...runs].some((run) => run.props.cell === cell);
}
