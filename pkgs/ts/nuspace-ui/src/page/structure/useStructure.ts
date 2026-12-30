// The structural writes: create, remove and move, each an event the Page hears.
//
// A create that asks for focus parks its request at once under the token of
// the add (../focus), which then names the made Block, whose markdown editor
// takes it, and whatever text it carries, when it takes commands. One that
// does not is landed on once the Block is there: selected, with a request for
// its markdown editor, so a Block that draws one gets the caret and one that
// does not stays selected, Enter away from what it draws.
//
// `remove` is the one way to remove. Every gesture that removes Blocks goes
// through it, so they all hide the Blocks until the Page drops them, drop
// their requests, and send the caret where the caller says. A delete is one
// that says so in a toast, with an Undo for as long as the Page is there.

import type { Path } from "@nustackdev/ui-core";
import { dismissToast, pathKey, toast } from "@nustackdev/ui-kit";
import { useCallback, useEffect, useRef } from "react";
import { awaitAdded } from "../../core/answers";
import { emitPage } from "../../core/wire";
import type { FocusRequest, FocusTarget, PageModel, Place, Withdrawal } from "../api";
import type { FocusRouting } from "../focus/useFocusRouting";
import { stepRows } from "../layout/model";
import type { InputLine } from "../state";

export function useStructure(
	page: Path,
	{ blocks, layout, patch, read, rootRef, index }: PageModel,
	{ request, rekey, drop, abandon, focus, select, visit }: FocusRouting,
) {
	/** A Block made with nothing asked for, landed on once it is there. */
	const landing = useRef<string | null>(null);

	const land = useCallback(() => {
		const id = landing.current;
		if (id === null || index(id) < 0) return;
		landing.current = null;
		visit(id);
		request(id, { at: "end" });
	}, [index, visit, request]);
	const landNow = useRef(land);
	landNow.current = land;

	// The answer and the render of the Block come in either order: whichever is
	// second lands it.
	useEffect(() => land(), [land]);

	const key = pathKey(page);
	/**
	 * A Block made by `recipe` at `at`. `line` is the input line that feeds the
	 * request. `then` gets the new id, "" when there is none.
	 */
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const create = useCallback(
		(
			{ after }: Place,
			recipe: string,
			want?: FocusRequest,
			line?: InputLine,
			then?: (id: string) => void,
		): void => {
			const token = awaitAdded((id) => {
				if (!id) abandon(token);
				else if (want) rekey(token, id);
				else {
					landing.current = id;
					landNow.current();
				}
				then?.(id);
			});
			if (want) request(token, want, line);
			emitPage(page, "membership.add", { token, recipe, after });
		},
		[key, abandon, rekey, request],
	);

	/** Out of sight now; `remove` sends it, `restore` shows them again. Either, once. */
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const withdraw = useCallback(
		(ids: string[]): Withdrawal => {
			const stays = (id: string) => !ids.includes(id);
			patch((e) => ({
				leaving: [...e.leaving, ...ids.filter((id) => !e.leaving.includes(id))],
				selected: e.selected.filter(stays),
				anchor: e.anchor && stays(e.anchor) ? e.anchor : null,
			}));
			let open = true;
			const once = (f: () => void) => () => {
				if (open) f();
				open = false;
			};
			return {
				remove: once(() => {
					emitPage(page, "membership.remove", { blocks: ids });
					drop((r) => !stays(r.block));
				}),
				restore: once(() => patch((e) => ({ leaving: e.leaving.filter(stays) }))),
			};
		},
		[key, drop, patch],
	);

	const remove = useCallback(
		(ids: string[], target?: FocusTarget) => {
			const above = blocks[Math.min(...ids.map(index)) - 1];
			withdraw(ids).remove();
			if (target) {
				focus(target);
				return;
			}
			// The Block above takes the selection, and the Page the keyboard.
			select(above ? [above.id] : []);
			rootRef.current?.focus({ preventScroll: true });
		},
		[blocks, focus, index, rootRef, select, withdraw],
	);

	/** The toasts that offer an Undo. */
	const undos = useRef<number[]>([]);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	useEffect(() => () => undos.current.splice(0).forEach(dismissToast), [key]);

	/** `remove` of selected Blocks, or from a menu: as it may take a lot at once, it can be undone. */
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const discard = useCallback(
		(ids: string[]) => {
			remove(ids);
			const undo = toast({
				title: ids.length === 1 ? "Block deleted" : `${ids.length} blocks deleted`,
				action: {
					label: "Undo",
					onClick: () => {
						emitPage(page, "membership.restore", { blocks: ids });
						// The keyboard comes back with them, from the toast.
						select(ids);
					},
				},
			});
			undos.current.push(undo);
		},
		[key, remove, select],
	);

	/** The rows that hold the selected Blocks one up or down, together. */
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const step = useCallback(
		(dir: -1 | 1) => {
			const rows = stepRows(layout, read().selected, dir);
			if (rows) emitPage(page, "arrangement.reorder", { rows });
		},
		[key, layout, read],
	);

	return { create, remove, discard, withdraw, step };
}

export type Structure = ReturnType<typeof useStructure>;
