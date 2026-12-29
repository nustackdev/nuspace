// Which Cells are unfolded. The tab keeps it (`unfolded`), so it is there
// again after a reload. A click shows at once: it is kept here until the
// server says the same, so the answer to a first click never undoes a second.

import { useProp } from "@nustackdev/ui-kit";
import { useCallback, useEffect, useMemo, useState } from "react";
import { emitSidebar, SIDEBAR } from "../core/wire";

const NONE: ReadonlyMap<string, boolean> = new Map();

/** The unfolded Cells, and how to fold (`false`) or unfold one. */
export function useUnfolded(): [ReadonlySet<string>, (cell: string, open: boolean) => void] {
	// A new list with every write, which is what the effect goes by.
	const told = useProp<string[] | null>(SIDEBAR, "unfolded", null);
	const [asked, setAsked] = useState(NONE);

	useEffect(() => {
		setAsked((was) => {
			// Another session has heard none of it.
			if (!told) return NONE;
			const left = [...was].filter(([cell, open]) => told.includes(cell) !== open);
			return left.length === was.size ? was : new Map(left);
		});
	}, [told]);

	const unfolded = useMemo(() => {
		const out = new Set(told);
		for (const [cell, open] of asked) {
			if (open) out.add(cell);
			else out.delete(cell);
		}
		return out;
	}, [told, asked]);

	const fold = useCallback((cell: string, open: boolean) => {
		setAsked((was) => new Map(was).set(cell, open));
		emitSidebar("cell.fold", { cell, open });
	}, []);

	return [unfolded, fold];
}
