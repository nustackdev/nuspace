// What every slot shares on the shell, and what goes when a slot closes.
//
// Each open slot is its own Slot node under `<shell>/slots/<slot>`
// (./state.ts), and what it draws hangs under `<shell>/ui/<slot>`
// (./address.ts). The shell node keeps only what all slots share: the `/`
// menu's entries (`cell_specs`, seeded at boot).
//
// ## A closed slot goes at once
//
// The route changes first, here: a slot no longer open has its node dropped
// at once (`settleSlots`), before the server's erase comes back a round trip
// later. Both are safe; a write for it in between brings an empty node back
// for the erase to take.
//
// ## A closed slot leaves nothing drawn behind
//
// What a slot's run drew stays in the tree after it closes: nav stops the
// run, and nothing on the wire takes the drawing down. Reopened, the slot
// would draw it again until the new run erases it. So the browser takes it
// down itself: a slot's UI goes when it closes, and a frame from the run that
// drew it is refused until the slot opens again (`admits`, on the socket).
// Reopening clears it once more before the slot is asked for, so a reopened
// slot always starts from nothing drawn.

import type { Frame, Path } from "@nustackdev/ui-core";
import { nodeAt, pathKey, tree, useProps } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import type { CellSpec } from "../plane/types";
import { SLOTS, slotUiPath } from "./address";

// -- Closed slots --------------------------------------------------------------

/** The UI of each closed slot, by slot id: taken down, and refused until it reopens. */
const closed = new Map<string, Path>();
/** Every path in `closed`, keyed, for the one lookup a frame costs. */
const refused = new Set<string>();
/** How deep a slot's UI root is. Every one is the same depth: one shell. */
let slotDepth = 0;

function takeDown(ui: Path): void {
	if (nodeAt(ui)) tree.getState().remove(ui);
}

/**
 * Whether an inbound frame may land. False for one under the UI of a closed
 * slot: a late frame from the run it stopped, which would draw it back into
 * the tree for the next open to show.
 */
export function admits(frame: Frame): boolean {
	if (refused.size === 0 || frame.ref.length < slotDepth) return true;
	return !refused.has(pathKey(frame.ref.slice(0, slotDepth)));
}

/**
 * Settle the slots against `open`, the slot ids shown now. Run when the
 * route changes, before the open slots are asked for.
 *
 * A slot no longer open has its node dropped, and its UI taken down and
 * refused. A slot open again has its refusal lifted and what is left of its
 * UI cleared, so nothing a reopened slot shows predates it.
 */
export function settleSlots(shell: Path, open: readonly string[]): void {
	for (const id of open) {
		const ui = closed.get(id);
		if (!ui) continue;
		closed.delete(id);
		refused.delete(pathKey(ui));
		takeDown(ui);
	}
	const slots = [...shell, SLOTS];
	for (const [id] of nodeAt(slots)?.children ?? []) {
		if (open.includes(id)) continue;
		const ui = slotUiPath(shell, id);
		closed.set(id, ui);
		slotDepth = ui.length;
		refused.add(pathKey(ui));
		takeDown(ui);
		tree.getState().remove([...slots, id]);
	}
}

// -- Reads -------------------------------------------------------------------

const EMPTY_CELL_SPECS: CellSpec[] = [];

/** The `/` menu's entries, in registry order, off the mount's props. */
export function useCellSpecs(path: Path): CellSpec[] {
	const raw = useProps(path).cell_specs;
	return useMemo(() => {
		if (!Array.isArray(raw)) return EMPTY_CELL_SPECS;
		const out: CellSpec[] = [];
		for (const r of raw) {
			if (!r || typeof r !== "object") continue;
			const o = r as Record<string, unknown>;
			const name = typeof o.name === "string" ? o.name : "";
			if (!name) continue;
			const label = typeof o.label === "string" && o.label ? o.label : name;
			const text = (k: string) => (typeof o[k] === "string" ? (o[k] as string) : "");
			const names = (k: string) => (Array.isArray(o[k]) ? (o[k] as unknown[]).map(String) : []);
			out.push({
				name,
				label,
				group: text("group"),
				icon: text("icon"),
				description: text("description"),
				tags: names("tags"),
			});
		}
		return out.length ? out : EMPTY_CELL_SPECS;
	}, [raw]);
}
