// Which Run of a Cell is on the screen. The server speaks of Cells, addresses
// hold Runs, and this goes from one to the other.

import type { Path, TreeNode } from "@nustackdev/ui-core";
import { useChildFold } from "@nustackdev/ui-kit";

function cellOf(_run: string, node: TreeNode): string {
	const { cell } = node.props;
	return typeof cell === "string" ? cell : "";
}

function byCell(cells: ReadonlyMap<string, string>): ReadonlyMap<string, string> {
	const runs = new Map<string, string>();
	for (const [run, cell] of cells) if (cell) runs.set(cell, run);
	return runs;
}

function same(a: ReadonlyMap<string, string>, b: ReadonlyMap<string, string>): boolean {
	return a.size === b.size && [...a].every(([cell, run]) => b.get(cell) === run);
}

/** The Runs directly at `path`, by their Cell: the last one of each. A node without a Cell is none. */
export function useRuns(path: Path): ReadonlyMap<string, string> {
	return useChildFold(path, cellOf, byCell, "node", same);
}
