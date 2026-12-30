// The prose set's rules: one table per place an intent comes from.
//
// A rule answers one kind of intent. `when` asks whether it applies, of the
// page API and the block's markdown handle only, never of the DOM, the caret or
// which Recipe made a block. `run` acts through the same two. The first rule of
// the intent's kind whose `when` holds runs, and the set answers true; none
// does and the core does its own default (../intents.ts). So declining is
// always safe: a rule that does not apply leaves the key to the page or the
// editor, exactly as if no sugar were there.
//
// Every rule has its way back, written next to it (`back`, and why in the
// comment above it). A forward rule whose inverse would need convoluted
// logic does not go in. They are:
//
//   R1  the input line: typed text or Enter makes a prose block holding it
//   R2  Backspace in a blank prose block removes it, the caret above
//   R6  `/` in a blank prose block stands the menu in for it
//   R7  Cmd+Enter at the end of the text opens an input line below
//   R8  the arrows cross into the prose block that way, from a prose block
//       or an empty input line, and stop at the island's edge
//   R10 Shift+arrow at the edge spills into block selection
//   merge  Backspace at the very start of a prose block with text joins it
//          onto the end of the prose block above
//   split  Cmd+Enter with text after the caret moves that text into a new
//          prose block below
//
// Merge and split are each other's way back. Both are composed from the
// handle's own commands (append, tail, cut) and the page's create and
// remove, ordered so that the text is always in at least one block: merge
// appends and saves above before it removes, split hands the tail to the
// new block and saves the cut here only once that block has stored it.
//
// Each rule that writes checks first what the kind of the Page allows
// (`api.can`): R2 and merge need `remove`, R7 and split `insert`, R6 both. R1
// needs nothing, as there is no input line without `append`.
//
// The arrows keep to an island: a run of prose blocks and input lines with
// nothing else in between, read as one document. Leaving it is
// not an arrow's to do. At its edge, a block of another class that way, the
// caret stays, as at the end of a document; Shift+arrow (R10) is the way
// out into block selection, Escape and a click the others.

import type { FocusAt, LeaveDir, MarkdownIntent } from "@softstone/ui/markdown";
import { PROSE } from "../../core/wire";
import type { FocusTarget, PageApi } from "../api";
import type { InputIntent } from "../intents";

/** What a rule is asked: where the intent came from, the intent, the page. */
export type Ctx<I, At> = { at: At; i: I; api: PageApi };

// `when` and `run` are methods, not function fields, so a rule written over
// one kind of intent is still a rule over all of them (`One` below).
export interface Rule<I extends { kind: string }, At> {
	/** Its name in the list above. */
	rule: string;
	/** The kind of intent it answers. */
	on: I["kind"];
	/** Whether it applies, asked of the page and the handle only. */
	when(x: Ctx<I, At>): boolean;
	run(x: Ctx<I, At>): void;
	/** Its way back: the rule or gesture that undoes it. */
	back: string;
}

/** A rule over one kind of intent, seeing that kind only. */
type One<I extends { kind: string }, At, K extends I["kind"]> = Rule<
	Extract<I, { kind: K }>,
	At
> & {
	on: K;
};

const rule =
	<I extends { kind: string }, At>() =>
	<K extends I["kind"]>(r: One<I, At, K>): Rule<I, At> =>
		r;

const doc = rule<MarkdownIntent, string>();
const line = rule<InputIntent, string | null>();

/** The first rule of the intent's kind that applies, run. True when one did. */
export function answer<I extends { kind: string }, At>(
	rules: readonly Rule<I, At>[],
	x: Ctx<I, At>,
): boolean {
	const r = rules.find((r) => r.on === x.i.kind && r.when(x));
	if (!r) return false;
	r.run(x);
	return true;
}

/* ============================== reads ==================================== */

/** Whether block `id` is prose. */
function prose(api: PageApi, id: string): boolean {
	return api.blocks.find((b) => b.id === id)?.classes.includes(PROSE) ?? false;
}

function backward(dir: LeaveDir): boolean {
	return dir === "up" || dir === "left";
}

/** Where the caret lands crossing into a block: under x going up or down, at the near edge sideways. */
function landing(dir: LeaveDir, x: number): FocusAt {
	if (dir === "up") return { x, edge: "last" };
	if (dir === "down") return { x, edge: "first" };
	return dir === "left" ? "end" : "start";
}

/**
 * What R8 meets leaving `block` that way: the prose block there, a block of
 * another class (`edge`, the island ends), or null when it is not R8's to
 * say: an input line in between, which the core's step goes into, or nothing
 * at all.
 */
function across(
	api: PageApi,
	block: string,
	dir: LeaveDir,
	x: number,
): { block: string; at: FocusAt } | "edge" | null {
	const b = api.beside(block, backward(dir) ? "up" : "down");
	if (b.line || !b.block) return null;
	return prose(api, b.block) ? { block: b.block, at: landing(dir, x) } : "edge";
}

/**
 * The block an input line after `after` (null: the top) meets that way: the
 * block it hangs off going up, the next one going down. Its id when it is
 * prose, `edge` when it is of another class, null when there is none.
 */
function toward(api: PageApi, after: string | null, dir: "up" | "down"): string | "edge" | null {
	const i = after === null ? -1 : api.index(after);
	if (after !== null && i < 0) return null;
	const id = dir === "up" ? after : api.blocks[i + 1]?.id;
	if (!id) return null;
	return prose(api, id) ? id : "edge";
}

/**
 * Where the caret goes when `block` is removed from under it: the end of the
 * block above, else the start of the one below, else the line at the end.
 */
function beyond(api: PageApi, block: string): FocusTarget {
	const up = api.beside(block, "up").block;
	if (up) return { block: up, at: "end" };
	const down = api.beside(block, "down").block;
	return down ? { block: down, at: "start" } : "end line";
}

/* ============================== the tables =============================== */

/** Intents from a prose block's markdown editor, the block's id at `at`. */
export const editorRules: Rule<MarkdownIntent, string>[] = [
	// R2. Backspace with nothing written removes the block, the caret going to
	// the end of whatever block is above, or from the top one to what is below. Back:
	// R7 at the end of the block above opens a line, and typing there is R1.
	doc({
		rule: "R2",
		on: "erase",
		when: ({ at, i, api }) =>
			api.can.remove && i.dir === "back" && api.editor(at)?.blank() === true,
		run: ({ at, api }) => api.remove([at], beyond(api, at)),
		back: "R7 + R1",
	}),
	// Merge. Backspace at the very start of a block with text (the editor
	// reports it only there), with a prose block right above (no input line
	// in between): its text goes onto the end of that one, joined at a
	// paragraph break, the only join markdown can store, and this block goes.
	// The caret goes to the join at once, where append left the selection;
	// into a blank block above, append replaces its empty paragraph and the
	// caret is at the text's start. The top block, or another class above,
	// and Backspace does nothing. Back: split at the join.
	//
	// One move on screen: the text joins above and this block goes out of
	// sight in the same frame (`withdraw`). In the store it is two, in order:
	// the delete is sent only once the one above provably took the text (its
	// markdown changed) and Nu has read that back (`saved`), so the text is
	// never in neither block. Written to in the meantime, this block is no
	// longer what was appended, or the one above no longer holds it, or the
	// one above went: this block comes back, the text in both rather than an
	// edit lost with the delete.
	doc({
		rule: "merge",
		on: "erase",
		when: ({ at, i, api }) => {
			const b = api.beside(at, "up");
			return (
				api.can.remove &&
				i.dir === "back" &&
				!b.line &&
				b.block !== null &&
				prose(api, b.block) &&
				api.editor(b.block) !== null
			);
		},
		run: ({ at, api }) => {
			const up = api.beside(at, "up").block;
			const into = up ? api.editor(up) : null;
			const from = api.editor(at);
			if (!up || !into || !from) return;
			const text = from.markdown();
			const before = into.markdown();
			into.append(text);
			// It took nothing (read-only meanwhile, or nothing to add): stop here.
			if (into.markdown() === before) return;
			into.commit();
			api.focus({ block: up, at: "kept" });
			const out = api.withdraw([at]);
			into.saved(
				() => {
					const here = api.editor(at);
					const moved = here?.markdown() === text && into.markdown().includes(text.trim());
					if (moved) out.remove();
					else out.restore();
				},
				() => out.restore(),
			);
		},
		back: "split",
	}),

	// R6. `/` in a blank block (the editor reports it only there) puts the
	// menu in its place, and a pick replaces it. Back: Escape brings the block
	// back with the caret in it.
	doc({
		rule: "R6",
		on: "slash",
		when: ({ at, api }) => api.can.insert && api.can.remove && api.editor(at)?.blank() === true,
		run: ({ at, api }) => api.standIn(at),
		back: "Escape",
	}),

	// R7. Cmd+Enter with nothing but empty lines after the caret opens an
	// input line below, remembering the caret. The empty lines go first (the
	// handle's split, which at the end cuts only those), so the Enter that
	// led here leaves nothing behind. Back: Escape there puts the caret back,
	// at the end of the text.
	doc({
		rule: "R7",
		on: "break",
		when: ({ i, api }) => api.can.insert && i.at === "end",
		run: ({ at, api }) => {
			const here = api.editor(at);
			if (here && !here.blank()) here.split();
			api.openInput(at, { block: at, at: "kept" });
		},
		back: "Escape",
	}),
	// Split. Cmd+Enter with text after the caret (at the very start that is
	// all of it, leaving this block blank; in a list it cuts the list): a block
	// from the Recipe that writes prose below, handed the text after the caret, the
	// caret at its start. Back: merge, Backspace at the new block's start.
	//
	// One move on screen: the new block shows holding the tail in the same
	// frame the tail leaves here (the handle's held `cut`). In the store it
	// is two, in order: this block saves the cut only once the new block's
	// text is in (`saved`), so the tail is never in neither. The new block
	// gone or rewritten before then, the cut is undone. A block that never
	// takes the tail, or holds something else, leaves it here uncut. And
	// written here meanwhile (another tab, a program), what follows the
	// caret is no longer what was handed over, so nothing is cut: the text
	// in both blocks rather than in neither.
	doc({
		rule: "split",
		on: "break",
		when: ({ i, api }) => api.can.insert && i.at === "mid" && api.writer(PROSE) !== null,
		run: ({ at, api }) => {
			const recipe = api.writer(PROSE);
			const from = api.editor(at);
			if (!recipe || !from) return;
			const tail = from.tail();
			api.create({ after: at }, recipe, {
				at: "start",
				markdown: tail,
				landed: (into) => {
					// Compared as the editor writes it back, which may differ from
					// the cut only in trailing blank lines. Any other difference
					// leaves both: a text in two blocks is a nuisance, in none a loss.
					if (into.blank() || into.markdown().trim() !== tail.trim()) return;
					const here = api.editor(at);
					if (!here || here.tail() !== tail) return;
					into.commit();
					const cut = here.cut();
					into.saved(
						// The new block no longer holding the tail (its text deleted or
						// rewritten meanwhile): the tail comes back here.
						() => (into.markdown().includes(tail.trim()) ? cut.keep() : cut.undo()),
						() => cut.undo(),
					);
				},
			});
		},
		back: "merge",
	}),

	// R8. An arrow out of the text lands in the prose block that way, under
	// the caret going up or down. A block
	// of another class that way is the island's edge: the caret stays. Back:
	// the opposite arrow, which is R8 again from the other side.
	doc({
		rule: "R8",
		on: "leave",
		when: ({ at, i, api }) => !i.extend && across(api, at, i.dir, i.x) !== null,
		run: ({ at, i, api }) => {
			const to = across(api, at, i.dir, i.x);
			if (to && to !== "edge") api.focus(to);
		},
		back: "R8",
	}),

	// R10. Shift+arrow with the selection's head at the edge selects this
	// block and the next one that way, any class, anchored here, and Shift
	// goes on as block selection. Back: Escape, or a click back into the text.
	doc({
		rule: "R10",
		on: "leave",
		when: ({ at, i, api }) =>
			i.extend && api.beside(at, backward(i.dir) ? "up" : "down").block !== null,
		run: ({ at, i, api }) => {
			const next = api.beside(at, backward(i.dir) ? "up" : "down").block;
			if (next) api.select(backward(i.dir) ? [next, at] : [at, next], at);
		},
		back: "Escape",
	}),
];

/** Typed text or Enter on the input line, the block it sits after at `at`. */
export const inputRules: Rule<InputIntent, string | null>[] = [
	// R1. Typing writes: a block from the Recipe that writes prose, the text typed into it
	// as the person's own keys once its editor is there, the keys typed
	// meanwhile going along. Back: delete the text, then R2.
	line({
		rule: "R1",
		on: "text",
		when: ({ api }) => api.writer(PROSE) !== null,
		run: ({ at, i, api }) => {
			const recipe = api.writer(PROSE);
			if (recipe) api.create({ after: at }, recipe, { at: "end", text: i.text });
		},
		back: "R2",
	}),
	// R1 with nothing typed: an empty prose block, the caret in it. Back: R2.
	line({
		rule: "R1",
		on: "enter",
		when: ({ api }) => api.writer(PROSE) !== null,
		run: ({ at, api }) => {
			const recipe = api.writer(PROSE);
			if (recipe) api.create({ after: at }, recipe, { at: "end" });
		},
		back: "R2",
	}),
	// R8 from the line: leaving it empty (Up, Left or Backspace up, Down or
	// Right down) puts the caret in the prose block that way, at its end above
	// and its start below, so the line sits in the writing flow. A block of
	// another class that way is the island's edge: the caret stays. No block,
	// the core's, which stays where it is. Back: the
	// opposite arrow, R8 from that block, into the end line; a summoned line
	// went as the caret left it.
	line({
		rule: "R8",
		on: "leave",
		when: ({ at, i, api }) => toward(api, at, i.dir) !== null,
		run: ({ at, i, api }) => {
			const to = toward(api, at, i.dir);
			if (to && to !== "edge") api.focus({ block: to, at: i.dir === "up" ? "end" : "start" });
		},
		back: "R8",
	}),
];
