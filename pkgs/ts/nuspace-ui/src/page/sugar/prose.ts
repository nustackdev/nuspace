// The prose set: writing across prose Blocks as one document.
//
// Bound to the `prose` class, which says: this Block draws exactly one kit
// markdown editor, and its value is markdown. Which Recipe made it is never
// looked at. The set is its rules (./rules.ts) and its hints.

import { formatShortcut } from "@nustackdev/ui-kit";
import { PROSE } from "../../core/wire";
import type { Sugar } from ".";
import { answer, editorRules, inputRules } from "./rules";

/** On the input line and in a blank prose Block: typing writes, `/` opens the menu. */
const WRITE_HINT = "Write, or press / for blocks";

/** On the empty last line of a prose Block with text: the way out below. */
const NEW_BLOCK_HINT = `${formatShortcut(["mod", "enter"])} new block below`;

export const prose: Sugar = {
	class: PROSE,
	onEditor: (block, i, api) => answer(editorRules, { at: block, i, api }),
	onInput: (after, i, api) => answer(inputRules, { at: after, i, api }),
	inputHint: WRITE_HINT,
	editorHint: { blank: WRITE_HINT, tail: NEW_BLOCK_HINT },
};
