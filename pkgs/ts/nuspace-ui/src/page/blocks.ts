// The Blocks of a Page, as its editor walks them: one record for each, in
// order. The Page says which ones and in what order, the tree says which Run
// of each is on the screen.
//
// A record reads the rest off the node of the Run when it is asked, so the
// editor reads a Block's facts at event time and never renders for them.

import type { Path } from "@nustackdev/ui-core";
import { nodeAt, pathKey } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { useRuns } from "../core/runs";

export type Block = {
	id: string;
	/** Where its Run draws. With no Run on the screen, an address where nothing ever is. */
	path: Path;
	/** The class of its Cell: what a sugar (./sugar) binds to. */
	readonly classes: readonly string[];
	/** Its Run ended, well or not: it draws nothing more. */
	readonly over: boolean;
};

const NO_CLASSES: string[] = [];

function record(id: string, path: Path): Block {
	return {
		id,
		path,
		get classes() {
			const cls = nodeAt(path)?.props.cls;
			return Array.isArray(cls) ? cls : NO_CLASSES;
		},
		get over() {
			const state = nodeAt(path)?.props.state;
			return state === "ok" || state === "failed";
		},
	};
}

/** The Blocks `ids` of the Page at `page`. A new list when the ids move or one gets another Run. */
export function useBlocks(page: Path, ids: readonly string[]): Block[] {
	const runs = useRuns(page);
	const key = pathKey(page);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	return useMemo(
		() => ids.map((id) => record(id, [...page, runs.get(id) ?? ""])),
		[key, ids, runs],
	);
}
