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
// down itself: a slot's UI goes when it closes, and a frame under it is
// refused until the slot opens again (`admits`, on the socket). Reopening
// clears it once more before the slot is asked for, so a reopened slot always
// starts from nothing drawn.
//
// ## A restarted slot shows one run
//
// Each run draws under its own subtree (`<shell>/ui/<slot>/<run>`,
// ./address.ts) and the slot draws one, `drawn` (./state.ts). Once the run
// the device names has painted, the slot swaps to it (`swapRun`): the runs
// named before it go, and a late frame of one is refused. A run not named
// yet keeps its early frames. The runs refused per slot are the
// last few replaced, and go with the slot.

import type { Frame, Path } from "@nustackdev/ui-core";
import { nodeAt, pathKey, tree, useProps } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { forgetShown } from "../cellframe/shown";
import type { CellSpec } from "../plane/base/types";
import { runUiPath, SLOTS, slotPath, slotUiPath } from "./address";

// -- Refused drawings ----------------------------------------------------------

/** The refused UI roots, by depth: a frame under one is dropped. */
const refused = new Map<number, Set<string>>();
/** The UI of each closed slot, by slot id: taken down, and refused until it reopens. */
const closed = new Map<string, Path>();
/** The run roots each open slot replaced, oldest first. */
const replaced = new Map<string, Path[]>();

/** How many replaced runs a slot keeps refusing: a late frame comes soon after its run went. */
const REPLACED_KEPT = 8;

function refuse(path: Path): void {
	let keys = refused.get(path.length);
	if (!keys) {
		keys = new Set();
		refused.set(path.length, keys);
	}
	keys.add(pathKey(path));
}

function admit(path: Path): void {
	const keys = refused.get(path.length);
	keys?.delete(pathKey(path));
	if (keys && !keys.size) refused.delete(path.length);
}

function takeDown(ui: Path): void {
	if (nodeAt(ui)) tree.remove(ui);
}

/**
 * Whether an inbound frame may land. False for one under the UI of a closed
 * slot, or of a run its slot replaced: a late frame of a run that stopped,
 * which would draw it back into the tree.
 */
export function admits(frame: Frame): boolean {
	for (const [depth, keys] of refused) {
		if (frame.ref.length >= depth && keys.has(pathKey(frame.ref.slice(0, depth)))) return false;
	}
	return true;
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
		admit(ui);
		takeDown(ui);
	}
	const slots = [...shell, SLOTS];
	for (const [id] of nodeAt(slots)?.children ?? []) {
		if (open.includes(id)) continue;
		const ui = slotUiPath(shell, id);
		closed.set(id, ui);
		refuse(ui);
		for (const run of replaced.get(id) ?? []) admit(run);
		replaced.delete(id);
		takeDown(ui);
		tree.remove([...slots, id]);
		forgetShown(id);
	}
}

/**
 * Slot `slot` draws run `run` from now on ("" for none): the runs named
 * before it (`named`, ./state.ts) go, and a late frame of one is refused. A
 * run not named yet keeps its early frames, and a run named after `run`
 * stays named. What the slot's PlaneRef calls once the run the device names
 * has painted, or at once for none.
 */
export function swapRun(shell: Path, slot: string, run: string): void {
	const at = slotPath(shell, slot);
	const node = nodeAt(at);
	if (!node || (node.props.drawn ?? "") === run) return;
	const named = Array.isArray(node.props.named) ? (node.props.named as string[]) : [];
	const upTo = run ? named.indexOf(run) : named.length;
	const gone = new Set(upTo < 0 ? named.filter((r) => r !== run) : named.slice(0, upTo));
	const drawn = typeof node.props.drawn === "string" ? node.props.drawn : "";
	if (drawn && drawn !== run) gone.add(drawn);
	tree.batch(() => {
		tree.setProps(at, { drawn: run, named: upTo < 0 ? [run] : named.slice(upTo) });
		const kept = replaced.get(slot) ?? [];
		for (const other of gone) {
			const root = runUiPath(shell, slot, other);
			takeDown(root);
			refuse(root);
			kept.push(root);
		}
		while (kept.length > REPLACED_KEPT) {
			const old = kept.shift();
			if (old) admit(old);
		}
		replaced.set(slot, kept);
	});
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
