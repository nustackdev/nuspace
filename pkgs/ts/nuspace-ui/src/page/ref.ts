// The node of a PageRun, as the editor reads it: the Blocks the Page puts on
// itself, in order. What the browser tells the Page goes out through
// `emitPage` (../core/wire.ts).

import type { Path } from "@nustackdev/ui-core";
import { shallowEqual, useNodeSelect } from "@nustackdev/ui-kit";
import { ROWS, type Row } from "../core/wire";

/** The Blocks a wire list of rows names, each once. */
function blocksOf(rows: unknown): string[] | null {
	if (!Array.isArray(rows)) return null;
	const named = (rows as Row[]).filter((r) => r?.kind === "block" && r.block);
	return [...new Set(named.map((r) => r.block))];
}

/** The ids of the Blocks on the Page at `path`, in order. Null until it has drawn. A new list only when they move. */
export function usePageRows(path: Path): readonly string[] | null {
	return useNodeSelect(path, (n) => blocksOf(n?.props[ROWS]), "node", shallowEqual);
}
