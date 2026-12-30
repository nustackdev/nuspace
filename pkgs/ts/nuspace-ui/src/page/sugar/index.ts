// The sugar layer: sets of rules bound to the class of a Block, on top of a
// Page that works without any of them.
//
// The core (..) is kind-blind: Blocks, order, classes, an input line and `/`
// to pick what to insert. A sugar set is how writing in it gets easier for
// Blocks of one class: it hears what the person tried to do (an intent,
// ../intents.ts) and answers true when it acted, through the Page's api
// (../api.ts) and the Block's markdown handle. It holds no state, attaches no
// listeners and queries no DOM. False, and the core does its own default.
//
// A set looks at classes only; which Recipe made a Block is never its
// business. This file is the one place a set is named.

import type { MarkdownIntent } from "@softstone/ui/markdown";
import type { PageApi } from "../api";
import type { InputIntent } from "../intents";
import { prose } from "./prose";

export interface Sugar {
	/** The class it is bound to: "prose". */
	class: string;
	/** An intent from the markdown editor of `block`, a Block of the class. */
	onEditor(block: string, i: MarkdownIntent, api: PageApi): boolean;
	/** An intent from the input line after `after` (null: the top). */
	onInput(after: string | null, i: InputIntent, api: PageApi): boolean;
	/** The input line's placeholder while this set has it. */
	inputHint: string;
	/**
	 * What the markdown editor of a Block of the class draws while it has the
	 * caret (softstone's `MarkdownHandle.hint`): on it blank, and on the empty
	 * last line of one with text. The core sets and clears them.
	 */
	editorHint: { blank: string; tail: string };
}

/** The sets, in the order they are offered an intent. */
export const SUGARS: readonly Sugar[] = [prose];
