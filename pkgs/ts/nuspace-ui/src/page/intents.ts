// What the person tried to do, and who decides what it means.
//
// Lower layers report intents, upper layers decide. A Block's markdown editor
// (softstone's markdown handle) reports a `MarkdownIntent`: the caret tried to
// leave it, Backspace on blank, `/` into a blank one, Cmd+Enter. The input
// line reports an `InputIntent`: text typed with the menu closed, Enter, or
// leaving it empty. Nothing reports more than that, and nothing above reads a
// lower layer's internals to find out.
//
//   editor intent   -> the sets bound to one of the Block's classes
//   input intent    -> the sets whose class a Recipe writes
//   each in list order until one answers true; none does: the core default
//
// The core defaults are what the Page does with no sugar at all:
//
//   leave, not extending   the neighbour is selected, or an input line in
//                          between takes the caret
//   anything else, editor  nothing, the editor goes on as if no host existed
//   input text             the menu opens, the text its query
//   input Enter            nothing
//   input leave            the neighbour is selected
//
// Hints are bound the same way. The input line shows the placeholder of the
// first set it would offer an intent to; a Block's markdown editor draws the
// hints of the first set bound to one of its classes, while the caret is in it
// (./focus/useCaret.ts).

import type { MarkdownIntent } from "@softstone/ui/markdown";
import type { Recipe } from "../core/wire";
import type { Dir, PageApi } from "./api";
import type { Sugar } from "./sugar";

/** On the input line, menu closed: text typed into it, Enter, or leaving it empty that way. */
export type InputIntent =
	| { kind: "text"; text: string }
	| { kind: "enter" }
	| { kind: "leave"; dir: Dir };

/** The Recipe that writes `cls`: the first in the order of the menu, null when none does. */
export function writerOf(recipes: readonly Recipe[], cls: string): string | null {
	return recipes.find((r) => r.writes === cls)?.id ?? null;
}

/** The sets the input line goes to: a Recipe writes their class. */
function writing(sugars: readonly Sugar[], recipes: readonly Recipe[]): Sugar[] {
	return sugars.filter((s) => writerOf(recipes, s.class) !== null);
}

/** The input line's placeholder, from the first set that writes. Undefined: the core's own. */
export function inputHint(
	sugars: readonly Sugar[],
	recipes: readonly Recipe[],
): string | undefined {
	return writing(sugars, recipes)[0]?.inputHint;
}

export type Router = {
	/** True when acted on. */
	editor: (block: string, i: MarkdownIntent) => boolean;
	/** True when a set claimed it. The core default is the line's own (./input/useGhosts.ts). */
	input: (after: string | null, i: InputIntent, api: PageApi) => boolean;
};

/** The routing for one render of one Page. `step` is the core's step out of a Block, false with nowhere to go. */
export function router({
	sugars,
	recipes,
	api,
	step,
}: {
	sugars: readonly Sugar[];
	recipes: readonly Recipe[];
	api: PageApi;
	step: (block: string, dir: Dir) => boolean;
}): Router {
	return {
		editor(block, i) {
			const classes = api.blocks.find((b) => b.id === block)?.classes ?? [];
			for (const s of sugars) {
				if (classes.includes(s.class) && s.onEditor(block, i, api)) return true;
			}
			if (i.kind !== "leave" || i.extend) return false;
			return step(block, i.dir === "up" || i.dir === "left" ? "up" : "down");
		},

		// The line hands in its own api: see `line` in ./Page.tsx.
		input: (after, i, lineApi) =>
			writing(sugars, recipes).some((s) => s.onInput(after, i, lineApi)),
	};
}
