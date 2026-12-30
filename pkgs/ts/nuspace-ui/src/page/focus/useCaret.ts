// Which Block the caret is in, and the two things that follow from it.
//
// A Block's row says when the caret arrives in what the Block draws, elsewhere
// in the row, or leaves it (../BlockFrame.tsx). That is the row's own focus,
// heard the way any element hears it; nothing is read out of an editor.
//
// Hints. The markdown editor of a Block whose class has a sugar set (../sugar)
// draws its hints while the caret is in it, so a hint is only ever on the line
// you are on.
//
// A Block removed from under the caret, by another window, a program or an
// agent: the caret goes to the end of the Block that was above it, else the
// line at the end. Any remove from here moves the caret first, so by the time
// the Page drops such a Block this does nothing.
//
// Browsers differ on what removing a focused element says: one is silent,
// another blurs it first with nowhere for the focus to go. So a blur to no
// element does not forget the Block (its hints still clear), and the caret is
// moved only if the page's focus is now nowhere: on the body, or outside this
// Page. A person who put it somewhere else meanwhile keeps it there.

import { useCallback, useEffect, useRef } from "react";
import type { FocusTarget, PageModel } from "../api";
import { SUGARS } from "../sugar";

export function useCaret(
	{ blocks, can, read, editorOf, rootRef }: PageModel,
	focus: (target: FocusTarget) => void,
) {
	/** The Block the caret is in, null when it is in none. */
	const at = useRef<string | null>(null);
	/** The Blocks as the last render had them, to find what was above a gone one. */
	const was = useRef(blocks);

	/**
	 * The caret arrived in what Block `id` draws ("ui"), elsewhere in its row,
	 * or left (null), `nowhere` when it left for no other element.
	 */
	const caret = useCallback(
		(id: string, where: "ui" | "row" | null, nowhere: boolean) => {
			const classes = blocks.find((b) => b.id === id)?.classes ?? [];
			// They say how to go on writing in another Block.
			const hints = where === "ui" && can.insert;
			const hint = hints && SUGARS.find((s) => classes.includes(s.class))?.editorHint;
			const doc = editorOf(id);
			doc?.hint(hint ? hint.blank : null, "blank");
			doc?.hint(hint ? hint.tail : null, "tail");
			if (where) at.current = id;
			else if (at.current === id && !nowhere) at.current = null;
		},
		[blocks, can, editorOf],
	);

	useEffect(() => {
		const before = was.current;
		was.current = blocks;
		const id = at.current;
		if (!id || blocks.some((b) => b.id === id)) return;
		at.current = null;
		const now = document.activeElement;
		if (now && now !== document.body && rootRef.current?.contains(now)) return;
		const { leaving } = read();
		const live = new Set(blocks.map((b) => b.id).filter((b) => !leaving.includes(b)));
		const up = before
			.slice(
				0,
				before.findIndex((b) => b.id === id),
			)
			.reverse()
			.find((b) => live.has(b.id));
		focus(up ? { block: up.id, at: "end" } : "end line");
	}, [blocks, read, focus, rootRef]);

	return caret;
}
