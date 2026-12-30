// The page's own keyboard: the block-selection regime.
//
// Only live while at least one block is selected. An input line owns its keys
// outright and stops them before they reach the page. So
// does a popup: a block's menu is portaled out of the page, but React still
// bubbles its keys up here, and a popup always owns the keyboard. A markdown
// editor lets the keys it takes bubble on, default prevented: spent all the same.

import { copyText } from "@nustackdev/ui-kit";
import type * as React from "react";
import { useCallback } from "react";
import type { PageModel } from "../api";
import type { Block } from "../blocks";
import { tabStop } from "../focus/focusable";
import type { FocusRouting } from "../focus/useFocusRouting";
import type { Structure } from "../structure/useStructure";

/**
 * Put the selected blocks on the clipboard, in page order: what each one
 * draws, as html and as plain text. A block that draws nothing adds nothing.
 */
function copyBlocks(ids: string[], blocks: Block[], elRefs: PageModel["elRefs"]): void {
	const drawn = blocks
		.filter((b) => ids.includes(b.id))
		.map((b) => elRefs.current.get(b.id)?.querySelector<HTMLElement>("[data-block-ui]"))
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

export function useBlockKeys(
	{ blocks, can, editor, patch, elRefs }: PageModel,
	{ visit, enterBlock, release }: Pick<FocusRouting, "visit" | "enterBlock" | "release">,
	/** Remove them, with an Undo, and move their rows (../structure/useStructure.ts). */
	{ discard, step }: Pick<Structure, "discard" | "step">,
) {
	return useCallback(
		(e: React.KeyboardEvent) => {
			// A key an editor took is spent. It bubbles here all the same, and
			// may have just made the selection (Shift+arrow spilling out of a
			// markdown editor): extending it again would take one block too many.
			if (e.defaultPrevented) return;
			const sel = editor.selected;
			if (sel.length === 0) return;
			if (!e.currentTarget.contains(e.target as Node)) return;
			const ids = blocks.map((b) => b.id);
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
				// From an editor inside a block, the copy is the editor's.
				if (e.target !== e.currentTarget) return;
				e.preventDefault();
				copyBlocks(sel, blocks, elRefs);
				return;
			}
			if (e.key === "Enter") {
				e.preventDefault();
				const b = blocks[last];
				if (b) enterBlock(b.id);
				return;
			}
			if (e.key === "Backspace" || e.key === "Delete") {
				e.preventDefault();
				if (can.remove) discard(sel);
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
				if (e.metaKey || e.ctrlKey) {
					step(dir);
					return;
				}
				if (e.shiftKey) {
					const anchor = editor.anchor ?? sel[0];
					const a = ids.indexOf(anchor);
					// The end that isn't the anchor moves, so a selection shrinks too.
					const head = (a === first ? last : first) + dir;
					if (head < 0 || head >= ids.length) return;
					const lo = Math.min(a, head);
					const hi = Math.max(a, head);
					patch({ selected: ids.slice(lo, hi + 1), anchor });
					return;
				}
				// Off either end it wraps round: down from the last block is the
				// first, up from the first is the last.
				const j = (dir < 0 ? first - 1 + ids.length : last + 1) % ids.length;
				visit(ids[j]);
				return;
			}
		},
		[
			blocks,
			can,
			discard,
			editor.anchor,
			editor.selected,
			elRefs,
			enterBlock,
			patch,
			release,
			step,
			visit,
		],
	);
}
