// Where a cell can be transferred to: another plane, picked from a list.
//
// The list is asked for when the cell's "Move to plane" picker opens, and
// only then: SpaceRef `targets` (../../../space/ref.ts), a page at a time, newest
// first, each answered once under its token with live web planes that are
// not system planes and the cursor of the next page. The picker asks page
// after page until it holds a screenful (`TARGETS_SCREEN`) or the cursor
// runs out, a page more on "More planes"; an empty page with a cursor is
// asked past at once. Nothing keeps it live, and each open asks again.
//
// The plane leaves itself out: a transfer to the cell's own plane is
// refused (that is a reorder, `move`). A system plane as the source is
// refused by the op too, and the refusal toasts.
//
// A transfer is a SpaceRef `transfer` and nothing more: the cell leaves this
// plane when its prog paints it gone, and lands on the other's.

import { useCallback, useEffect, useRef, useState } from "react";
import { UNTITLED } from "../../../core/looks";
import { ask } from "../../../space/ref";

/** How many targets the picker holds before it waits for "More planes". */
export const TARGETS_SCREEN = 40;

/** A plane a cell can go to, as the `targets` answer lists it. `""` for no title or icon. */
export type Target = { id: string; title: string; icon: string };

/** One page of targets, `{items, cursor}`. Entries with no id are dropped; `cursor` "" for the last page. */
export function coercePage(raw: unknown): { items: Target[]; cursor: string } {
	const r =
		raw && typeof raw === "object" && !Array.isArray(raw) ? (raw as Record<string, unknown>) : {};
	return { items: coerceTargets(r.items), cursor: typeof r.cursor === "string" ? r.cursor : "" };
}

/** A wire target list. Entries with no id are dropped. */
export function coerceTargets(raw: unknown): Target[] {
	if (!Array.isArray(raw)) return [];
	const out: Target[] = [];
	for (const e of raw) {
		if (!e || typeof e !== "object") continue;
		const r = e as Record<string, unknown>;
		const id = typeof r.id === "string" ? r.id : "";
		if (!id) continue;
		const text = (k: string) => (typeof r[k] === "string" ? (r[k] as string) : "");
		out.push({ id, title: text("title"), icon: text("icon") });
	}
	return out;
}

/**
 * Where a cell of plane `planeId` can go: every other target, in the order
 * the pages came (newest first), so a page more only appends. "Untitled" for
 * no title.
 */
export function targetsFrom(targets: readonly Target[], planeId: string): Target[] {
	return targets.filter((t) => t.id !== planeId).map((t) => ({ ...t, title: t.title || UNTITLED }));
}

/**
 * The targets the picker shows while `open`: null until the first page
 * lands, then every page asked so far. `more` asks the next page, null once
 * there is none.
 */
export function useTargets(open: boolean): { targets: Target[] | null; more: (() => void) | null } {
	const [targets, setTargets] = useState<Target[] | null>(null);
	const [cursor, setCursor] = useState("");
	const held = useRef(0);
	const off = useRef<(() => void) | null>(null);
	const page = useCallback((before: string) => {
		off.current?.();
		off.current = ask("targets", before ? { before } : {}, (raw) => {
			off.current = null;
			// No answer (offline, or the session ended): what is held stays, the wait ends.
			if (raw === undefined) {
				setTargets((was) => was ?? []);
				return;
			}
			const { items, cursor: next } = coercePage(raw);
			held.current += items.length;
			setTargets((was) => [...(was ?? []), ...items]);
			setCursor(next);
			// Short of a screen, or an empty page: ask on until it fills.
			if (next && held.current < TARGETS_SCREEN) page(next);
		});
	}, []);
	useEffect(() => {
		setTargets(null);
		setCursor("");
		held.current = 0;
		if (open) page("");
		return () => {
			off.current?.();
			off.current = null;
		};
	}, [open, page]);
	const more = useCallback(() => {
		held.current = 0;
		page(cursor);
	}, [cursor, page]);
	return { targets, more: cursor ? more : null };
}
