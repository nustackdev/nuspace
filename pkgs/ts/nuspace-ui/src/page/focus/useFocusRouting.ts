// Where the caret goes.
//
// Two ways, kept apart on purpose.
//
// Navigation is the core's own. Out of a Block, the next one gets *selected*
// and the Page takes keyboard focus; an input line in between takes the caret.
// Enter on a selected Block goes into what it draws: its markdown editor, the
// caret at its end, else its first field or control.
//
// Focus requests are how anything else asks for the caret: a sugar rule, the
// way back from an input line, a Block just made. A request parks in the
// editor state (../state.ts) and is consumed the moment nu-ui hands the
// handle of the Block's markdown editor (./useEditors.ts). Nothing guesses
// when a Block might be ready, so there is no timer and no watching the DOM.
// What ends a wait is an event too: the add fails, the Block's Run ends, or it
// draws and no markdown editor is there. Then its requests are abandoned, and
// text an input line fed it goes back into that line (`held`).
//
// At most one request pulls the caret: the newest. Asking again, selecting
// Blocks, pressing somewhere else, or the caret arriving in an input line
// settles the older ones. A settled request that carries something (text,
// markdown, a hook) still lands there, without the caret; one that carries
// nothing has nothing left to do and goes.

import type { MarkdownHandle } from "@softstone/ui/markdown";
import { useCallback, useLayoutEffect, useRef } from "react";
import type { Beside, Dir, FocusRequest, FocusTarget, PageModel } from "../api";
import type { InputLine, ParkedRequest } from "../state";
import { FOCUSABLE } from "./focusable";

/** Request ids, unique per window: the key the hooks are kept under. */
let seq = 0;

export function useFocusRouting({
	blocks,
	editor,
	patch,
	read,
	index,
	editorOf,
	rootRef,
	elRefs,
	reveal,
	endGhost,
	summonedGhost,
}: PageModel) {
	/** What a request's caller wants to hear once it lands, by request id. */
	const hooks = useRef(new Map<number, (doc: MarkdownHandle) => void>());

	/** Older requests, settled: they keep what they carry and stop pulling. */
	const settle = useCallback((requests: ParkedRequest[], keep?: (r: ParkedRequest) => boolean) => {
		const out: ParkedRequest[] = [];
		for (const r of requests) {
			if (keep?.(r)) out.push(r);
			else if (r.text || r.markdown || hooks.current.has(r.id)) out.push({ ...r, pull: false });
		}
		return out;
	}, []);

	/** Park a request for Block `block`; the newest one pulls. `line` is the input line that feeds it. */
	const request = useCallback(
		(block: string, { landed, ...ask }: FocusRequest, line?: InputLine) => {
			const id = ++seq;
			if (landed) hooks.current.set(id, landed);
			const ready = editorOf(block) !== null;
			patch((e) => ({
				requests: [...settle(e.requests), { ...ask, line, id, block, pull: true, ready }],
			}));
		},
		[editorOf, patch, settle],
	);

	/** Change the requests `which` picks. */
	const amend = useCallback(
		(which: (r: ParkedRequest) => boolean, f: (r: ParkedRequest) => ParkedRequest) =>
			patch((e) =>
				e.requests.some(which) ? { requests: e.requests.map((r) => (which(r) ? f(r) : r)) } : {},
			),
		[patch],
	);

	/** Requests parked under the token of an add now name the Block it made. */
	const rekey = useCallback(
		(token: string, block: string) => {
			const ready = editorOf(block) !== null;
			amend(
				(r) => r.block === token,
				(r) => ({ ...r, block, ready }),
			);
		},
		[amend, editorOf],
	);

	/** Drop requests for good, hooks and all. */
	const drop = useCallback(
		(gone: (r: ParkedRequest) => boolean) => {
			patch((e) => {
				const out = e.requests.filter(gone);
				for (const r of out) hooks.current.delete(r.id);
				return out.length ? { requests: e.requests.filter((r) => !out.includes(r)) } : {};
			});
		},
		[patch],
	);

	/** The person went somewhere else: no request pulls the caret any more. */
	const release = useCallback(() => {
		patch((e) => (e.requests.some((r) => r.pull) ? { requests: settle(e.requests) } : {}));
	}, [patch, settle]);

	/**
	 * Block `block` will not take its requests: they go, and text an input
	 * line was feeding it goes back into that line, one line of it.
	 */
	const abandon = useCallback(
		(block: string) => {
			const fed = read().requests.filter((r) => r.block === block && r.line);
			drop((r) => r.block === block);
			for (const { line, text = "" } of fed) {
				const back = text.replace(/\n+/g, " ").trim();
				if (line && back) patch((e) => ({ held: { ...e.held, [line]: back } }));
			}
		},
		[drop, patch, read],
	);

	/** The caret arrived in input line `line`: what it feeds pulls, nothing else does. */
	const wake = useCallback(
		(line: InputLine) => {
			patch((e) => {
				if (!e.requests.some((r) => r.pull || r.line === line)) return {};
				const requests = settle(e.requests, (r) => r.line === line);
				return { requests: requests.map((r) => (r.line === line ? { ...r, pull: true } : r)) };
			});
		},
		[patch, settle],
	);

	/** The markdown editor of `block` takes commands: its requests are ready. */
	const registered = useCallback(
		(block: string) =>
			amend(
				(r) => r.block === block && !r.ready,
				(r) => ({ ...r, ready: true }),
			),
		[amend],
	);

	// Consume what is ready, once the Block is drawn: a Block an input line was
	// standing in for shows again in the same render that readies it, and only
	// a drawn editor can take the caret.
	useLayoutEffect(() => {
		const ready = editor.requests.filter((r) => r.ready);
		if (ready.length === 0) return;
		// Gone again between registering and now: it waits for the next one.
		const docs = new Map(ready.map((r) => [r.id, editorOf(r.block)]));
		patch((e) => ({
			requests: e.requests.flatMap((r) =>
				!docs.has(r.id) ? [r] : docs.get(r.id) ? [] : [{ ...r, ready: false }],
			),
		}));
		for (const r of ready) {
			const doc = docs.get(r.id);
			if (!doc) continue;
			const landed = hooks.current.get(r.id);
			hooks.current.delete(r.id);
			if (r.markdown) doc.append(r.markdown);
			if (r.pull) {
				doc.focus(r.at);
				patch((e) => (e.selected.length ? { selected: [], anchor: null } : {}));
			}
			if (r.text) doc.type(r.text);
			landed?.(doc);
		}
	}, [editor.requests, editorOf, patch]);

	/** Select these Blocks and hand the keyboard to the Page. */
	const select = useCallback(
		(ids: string[], anchor?: string) => {
			patch((e) => ({
				selected: ids,
				anchor: anchor ?? ids[0] ?? null,
				requests: settle(e.requests),
			}));
			if (ids.length) rootRef.current?.focus({ preventScroll: true });
		},
		[patch, rootRef, settle],
	);

	/**
	 * A focus request. A Block with no markdown editor right now is landed on
	 * the way a new one is: selected, the request parked for an editor that may
	 * still come, so the caret has somewhere to be either way.
	 */
	const focus = useCallback(
		(target: FocusTarget) => {
			if (target === "end line") {
				release();
				endGhost.current?.focus();
				return;
			}
			const { block, at } = target;
			if (editorOf(block) === null && index(block) >= 0) select([block]);
			request(block, { at });
		},
		[editorOf, endGhost, index, release, request, select],
	);

	/** Navigation: the Block is selected and in view. */
	const visit = useCallback(
		(id: string) => {
			select([id]);
			reveal(id);
		},
		[reveal, select],
	);

	/** Whether the summoned line sits right above (`up`) or below the Block at `i`. */
	const lineBy = useCallback(
		(i: number, dir: Dir): boolean => {
			const { ghost } = read();
			const after = blocks[dir === "down" ? i : i - 1]?.id ?? null;
			return ghost !== null && summonedGhost.current !== null && ghost.after === after;
		},
		[blocks, summonedGhost, read],
	);

	/** What the caret meets leaving Block `id` that way. Blocks being removed are already gone from it. */
	const beside = useCallback(
		(id: string, dir: Dir): Beside => {
			const i = index(id);
			if (i < 0) return { block: null, line: false };
			const { leaving } = read();
			const rest = dir === "up" ? blocks.slice(0, i).reverse() : blocks.slice(i + 1);
			const block = rest.find((b) => !leaving.includes(b.id))?.id ?? null;
			const end = dir === "down" && block === null && endGhost.current !== null;
			return { block, line: lineBy(i, dir) || end };
		},
		[blocks, endGhost, index, lineBy, read],
	);

	/** Leave Block `id` that way and land wherever is next. False when there is nowhere: the top one, going up. */
	const step = useCallback(
		(id: string, dir: Dir): boolean => {
			const i = index(id);
			if (i < 0) return false;
			const next = beside(id, dir);
			if (lineBy(i, dir)) summonedGhost.current?.focus();
			else if (next.line) endGhost.current?.focus();
			else if (next.block) visit(next.block);
			else return false;
			return true;
		},
		[beside, endGhost, index, lineBy, summonedGhost, visit],
	);

	/** Enter on a selected Block: its markdown editor, else what it draws first. */
	const enterBlock = useCallback(
		(id: string) => {
			patch({ selected: [], anchor: null });
			if (editorOf(id)) {
				focus({ block: id, at: "end" });
				return;
			}
			const el = elRefs.current
				.get(id)
				?.querySelector<HTMLElement>(`[data-block-ui] :is(${FOCUSABLE})`);
			if (el) el.focus();
			else rootRef.current?.blur();
		},
		[editorOf, elRefs, focus, patch, rootRef],
	);

	return {
		request,
		amend,
		rekey,
		drop,
		release,
		registered,
		abandon,
		wake,
		focus,
		select,
		visit,
		step,
		beside,
		enterBlock,
	};
}

export type FocusRouting = ReturnType<typeof useFocusRouting>;
