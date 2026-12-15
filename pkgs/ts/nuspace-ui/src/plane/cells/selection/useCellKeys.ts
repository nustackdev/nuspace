// The plane's own keyboard: the cell-selection regime.
//
// Only live while at least one cell is selected. A focused editor (a source, a
// ghost) owns its keys outright and stops them before they reach the plane. So
// does a popup: a cell's menu is portaled out of the plane, but React still
// bubbles its keys up here, and a popup always owns the keyboard. A markdown
// editor lets the keys it takes bubble on, default prevented: spent all the same.
// Delete needs the remove switch, the keyboard move an arrangement enabled
// (../../base/ref.ts `canOf`); walking and selecting are every plane's.

import { copyText } from "@nustackdev/ui-kit";
import type * as React from "react";
import { useCallback } from "react";
import { deletedCells } from "../../../refs/toast";
import type { PlaneModel } from "../../base/api";
import type { Can } from "../../base/ref";
import type { Cell } from "../../base/types";
import { tabStop } from "../focus/focusable";

/**
 * Put the selected cells on the clipboard, in plane order: what each one
 * draws, as html and as plain text. A cell that draws nothing adds nothing.
 */
function copyCells(ids: string[], cells: Cell[], elRefs: PlaneModel["elRefs"]): void {
	const drawn = cells
		.filter((c) => ids.includes(c.id))
		.map((c) => elRefs.current.get(c.id)?.querySelector<HTMLElement>("[data-cell-ui]"))
		.filter((el): el is HTMLElement => el != null);
	const html = drawn.map((el) => el.innerHTML).join("");
	const plain = drawn.map((el) => el.innerText).join("\n");
	// Rich copy needs the async clipboard, a secure page only. Elsewhere, or
	// when it refuses, the plain text goes through the kit's fallback.
	const clip = window.isSecureContext ? navigator.clipboard : undefined;
	if (!clip?.write || typeof ClipboardItem === "undefined") {
		void copyText(plain);
		return;
	}
	const item = new ClipboardItem({
		"text/html": new Blob([html], { type: "text/html" }),
		"text/plain": new Blob([plain], { type: "text/plain" }),
	});
	clip.write([item]).catch(() => void copyText(plain));
}

export function useCellKeys(
	{ planeId, cells, editor, patch, elRefs }: PlaneModel,
	/** What the switches offer: `arrange` the keyboard move (Cmd/Ctrl+Up/Down), `remove` delete. */
	can: Can,
	{
		focusCell,
		enterCell,
		remove,
		moveSelected,
		release,
	}: {
		focusCell: (cell: Cell, place: "start" | "end", column?: number) => void;
		enterCell: (cell: Cell) => void;
		/** The one delete path (../structure/useStructure.ts). */
		remove: (ids: string[]) => void;
		moveSelected: (dir: -1 | 1) => void;
		/** Settle the focus requests: the person is elsewhere now. */
		release: () => void;
	},
) {
	return useCallback(
		(e: React.KeyboardEvent) => {
			// A key an editor took is spent. It bubbles here all the same, and
			// may have just made the selection (Shift+arrow spilling out of a
			// markdown editor): extending it again would take one cell too many.
			if (e.defaultPrevented) return;
			const sel = editor.selected;
			if (sel.length === 0) return;
			if (!e.currentTarget.contains(e.target as Node)) return;
			const ids = cells.map((b) => b.id);
			const first = ids.indexOf(sel[0]);
			const last = ids.indexOf(sel[sel.length - 1]);

			if (e.key === "Escape") {
				e.preventDefault();
				patch({ selected: [], anchor: null });
				release();
				return;
			}
			// Tab carries on from the selection: down to what comes after it,
			// the empty line at the end included, or up with Shift.
			if (e.key === "Tab" && e.target === e.currentTarget) {
				const edge = elRefs.current.get(e.shiftKey ? sel[0] : sel[sel.length - 1]);
				const stop = edge ? tabStop(e.currentTarget as HTMLElement, edge, e.shiftKey) : null;
				if (!stop) return;
				e.preventDefault();
				stop.focus();
				patch({ selected: [], anchor: null });
				return;
			}
			if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "c") {
				// From an editor inside a cell, the copy is the editor's.
				if (e.target !== e.currentTarget) return;
				e.preventDefault();
				copyCells(sel, cells, elRefs);
				return;
			}
			const vertical = e.key === "ArrowUp" || e.key === "ArrowDown";
			if (vertical && (e.metaKey || e.ctrlKey) && can.arrange) {
				e.preventDefault();
				moveSelected(e.key === "ArrowUp" ? -1 : 1);
				return;
			}
			if (e.key === "Enter") {
				e.preventDefault();
				const b = cells[last];
				if (b) enterCell(b);
				return;
			}
			if (e.key === "Backspace" || e.key === "Delete") {
				e.preventDefault();
				if (!can.remove) return;
				remove(sel);
				deletedCells(sel, planeId);
				return;
			}
			if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "a") {
				e.preventDefault();
				patch({ selected: ids, anchor: ids[0] ?? null });
				return;
			}
			if (e.key === "ArrowUp" || e.key === "ArrowDown") {
				e.preventDefault();
				const dir = e.key === "ArrowUp" ? -1 : 1;
				if (e.metaKey || e.ctrlKey) return;
				if (e.shiftKey) {
					const anchor = editor.anchor ?? sel[0];
					const a = ids.indexOf(anchor);
					const head = dir < 0 ? first - 1 : last + 1;
					if (head < 0 || head >= ids.length) return;
					const lo = Math.min(a, head);
					const hi = Math.max(a, head);
					patch({ selected: ids.slice(lo, hi + 1), anchor });
					return;
				}
				// Off either end it wraps round: down from the last cell is the
				// first, up from the first is the last.
				const j = (dir < 0 ? first - 1 + ids.length : last + 1) % ids.length;
				// Land the caret when the neighbour can hold one; otherwise the
				// selection just walks on, carrying the parked column with it.
				focusCell(cells[j], dir < 0 ? "end" : "start", editor.column ?? undefined);
				return;
			}
		},
		[
			planeId,
			cells,
			remove,
			editor.anchor,
			editor.column,
			editor.selected,
			can,
			elRefs,
			enterCell,
			focusCell,
			moveSelected,
			patch,
			release,
		],
	);
}
