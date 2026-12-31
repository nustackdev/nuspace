// Wiring for the two ghost inputs (./Ghost.tsx).
//
// Both ghosts run the same handlers. What differs is where they sit and
// whether they are allowed to go away: the end-of-page one is furniture, the
// summoned one is a passing offer. `after` is the block a ghost would create
// past, null at the top of the page, and it doubles as the ghost's identity, which is how the slash state can name one when neither of
// them has an id of its own.
//
// A ghost opened with a way back (`home`, a focus target: where the caret
// was writing, or the block a stand-in stands for) keeps it, and Escape takes
// it: the caret goes home as a focus request and a summoned ghost goes with
// it. Without one, Escape selects the block the ghost hangs off.
//
// Typed text, Enter and leaving with the menu closed are offered to the
// sugar first (`route`, ../intents.ts). Unclaimed, text opens the menu with
// it as the query, Enter does nothing, and leaving steps to the neighbour. A
// claim that made a block with a focus request leaves the request fed by this line (`line` on it, ../state.ts):
// the line shows its text and adds what is typed meanwhile, until the block's
// document takes it.

import { useCallback, useRef } from "react";
import { type MenuModel, OPENED } from "../../menu/useMenu";
import type { Dir, FocusTarget, PageModel } from "../api";
import type { FocusRouting } from "../focus/useFocusRouting";
import type { InputIntent } from "../intents";
import type { InputLine, ParkedRequest } from "../state";
import type { GhostProps } from "./Ghost";

export function useGhosts(
	{ blocks, editor, patch, index, rootRef, endGhost, summonedGhost }: PageModel,
	{
		visit,
		focus,
		select,
		drop,
		amend,
		wake,
		menu,
		route,
		hint,
	}: Pick<FocusRouting, "visit" | "focus" | "select" | "drop" | "amend" | "wake"> & {
		/** The `/` menu, for the line it is open on. */
		menu: MenuModel;
		/** Offer an intent from line `line` after `after`. True when a sugar claimed it. */
		route: (after: string | null, i: InputIntent, line: InputLine) => boolean;
		/** The placeholder, from the sugar. Undefined: the core's own. */
		hint?: string;
	},
) {
	/** The way back from the ghost that is after `after`, while it holds the caret. */
	const back = useRef<{ after: string | null; to: FocusTarget } | null>(null);

	/**
	 * Open a line after `after` (null: at the top) and put the caret in it.
	 * Right below the last block that is the end ghost, since a second empty
	 * line there would only make vertical travel pick between two. `home`
	 * is where Escape sends the caret; without one it selects the block above.
	 */
	const openInput = useCallback(
		(after: string | null, home?: FocusTarget) => {
			back.current = home ? { after, to: home } : null;
			const last = blocks.length ? blocks[blocks.length - 1].id : null;
			if (after === last) {
				patch({ ghost: null, slash: null });
				endGhost.current?.focus();
				return;
			}
			patch({ ghost: { after }, slash: null, selected: [], anchor: null });
		},
		[blocks, endGhost, patch],
	);

	/**
	 * Stand in for block `id` with the menu open: the block hides, the ghost
	 * takes its place, and a pick replaces it. Put away with nothing picked,
	 * the block comes back with the caret at its start.
	 */
	const standIn = useCallback(
		(id: string) => {
			back.current = { after: id, to: { block: id, at: "start" } };
			patch({
				ghost: { after: id, replace: id },
				slash: null,
				selected: [],
				anchor: null,
			});
		},
		[patch],
	);

	/** The request line `line` feeds, changed by `f`. */
	const feed = useCallback(
		(line: InputLine, f: (r: ParkedRequest) => ParkedRequest) => amend((r) => r.line === line, f),
		[amend],
	);

	/** Nothing was picked. Close the menu, and take the offer back. A block
	 *  this line was feeding still gets its text, without the caret. */
	const dismissGhost = useCallback(
		(after: string | null, transient: boolean) => {
			if (back.current?.after === after) back.current = null;
			patch((e) =>
				transient
					? { ghost: null, slash: null, held: { ...e.held, summoned: undefined } }
					: { slash: null },
			);
			feed(transient ? "summoned" : "end", (r) =>
				transient ? { ...r, pull: false, line: undefined } : { ...r, pull: false },
			);
		},
		[feed, patch],
	);

	/** Arrow out of a ghost into whichever block is that way, offered to the
	 *  sugar first (a summoned ghost goes once the sugar moves the caret, see
	 *  `line` in ../Page.tsx). With no block there the caret stays. */
	const leaveGhost = useCallback(
		(after: string | null, dir: Dir, transient: boolean) => {
			if (route(after, { kind: "leave", dir }, transient ? "summoned" : "end")) return;
			const i = after ? index(after) : -1;
			const target = blocks[dir === "up" ? i : i + 1];
			if (!target) return;
			if (transient) patch({ ghost: null });
			visit(target.id);
		},
		[blocks, index, patch, route, visit],
	);

	/** Escape with no menu open goes back where the ghost was opened from,
	 *  or else selects the block it hangs off, since the ghost itself cannot
	 *  be one. A summoned ghost goes either way. */
	const escapeGhost = useCallback(
		(after: string | null, transient: boolean) => {
			const home = back.current?.after === after ? back.current.to : null;
			patch((e) => ({ slash: null, ghost: transient ? null : e.ghost }));
			if (home) {
				back.current = null;
				// A request, taken once the block is drawn: a stand-in's block is
				// back by then.
				focus(home);
				return;
			}
			select(after && index(after) >= 0 ? [after] : []);
			rootRef.current?.focus({ preventScroll: true });
		},
		[focus, index, patch, rootRef, select],
	);

	/**
	 * One ghost's props. `after` is both where it sits and who it is.
	 *
	 * A plain function rather than a memo: it takes arguments that only the
	 * render knows, and what it returns goes straight into an element.
	 */
	const ghostProps = (after: string | null, transient: boolean): GhostProps => {
		const standing = transient && editor.ghost?.replace != null;
		const line: InputLine = transient ? "summoned" : "end";
		const fed = editor.requests.find((r) => r.line === line);
		return {
			hostRef: transient ? summonedGhost : endGhost,
			autoFocus: transient,
			openMenu: standing,
			hint,
			// The summoned ghost owns the menu over the end one sitting after the same block.
			query:
				editor.slash && editor.slash.after === after && (transient || editor.ghost?.after !== after)
					? editor.slash.query
					: null,
			// The line shows the paragraph being typed: Enter starts another.
			pending: fed ? (fed.text ?? "").slice((fed.text ?? "").lastIndexOf("\n") + 1) : null,
			onWake: () => {
				// Clicking a ghost leaves block-selection mode, exactly as
				// clicking into a block does. The block it feeds takes the caret
				// again when it lands, and nothing else will.
				patch((e) => (e.selected.length ? { selected: [], anchor: null } : {}));
				wake(line);
			},
			onOpenSlash: (anchor, query) =>
				patch({
					slash: { ...OPENED, after, query, anchor },
					selected: [],
					anchor: null,
				}),
			onInput: (i, el) => {
				if (route(after, i, line)) return;
				if (i.kind === "text") {
					patch({
						slash: { ...OPENED, after, query: i.text, anchor: el },
						selected: [],
						anchor: null,
					});
				}
			},
			held: editor.held?.[line] ?? null,
			onHeld: () => patch((e) => ({ held: { ...e.held, [line]: undefined } })),
			onPending: (text) =>
				feed(line, (r) => {
					const was = r.text ?? "";
					return { ...r, text: was.slice(0, was.lastIndexOf("\n") + 1) + text };
				}),
			onBreak: () => feed(line, (r) => ({ ...r, text: `${r.text ?? ""}\n` })),
			onDrop: () => drop((r) => r.line === line),
			field: menu.field,
			onQuery: menu.type,
			// A stand-in is there for the menu: putting the menu away puts it away.
			onKey: (e) => {
				if (standing && e.key === "Escape") {
					e.preventDefault();
					escapeGhost(after, transient);
					return true;
				}
				return menu.onKey(e);
			},
			onCloseSlash: () => (standing ? escapeGhost(after, transient) : patch({ slash: null })),
			onEscape: () => escapeGhost(after, transient),
			onLeave: (dir) => leaveGhost(after, dir, transient),
			onDismiss: () => dismissGhost(after, transient),
		};
	};

	/** The menu was put away from outside (a press past it): a stand-in goes
	 *  with it, its block coming back, and the caret stays where the press put
	 *  it rather than being pulled home. */
	const putAway = useCallback(() => {
		if (editor.ghost?.replace) {
			back.current = null;
			patch({ ghost: null, slash: null });
		} else patch((e) => (e.slash ? { slash: null } : {}));
	}, [editor.ghost, patch]);

	return { ghostProps, openInput, standIn, putAway };
}
