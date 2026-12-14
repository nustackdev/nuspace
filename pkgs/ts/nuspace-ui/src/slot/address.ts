// ============================== THE SEAM ==================================
//
// Where a slot and what it draws live in the tree, and it is the ONE place
// that knows. `nuspace/web/tab/rooting.py` is the other half.
//
//     <shell> / slots / <slot>                 the Slot node: plane, trail, fallback, run
//     <shell> / ui / <slot> / <run> / <plane>  the PlaneRef, drawn by the plane's prog
//     <shell> / ui / <slot> / <run> / <cell>   each cell's drawn UI, its own prog's
//
// Ids are unique across the space, so a plane id never collides with a cell
// id under one run, and the PlaneRef finds each child's UI beside its own
// node. Under the slot, not the plane: each slot owns its run, so two slots
// on one plane draw apart and never over each other. Under the run: a
// restarted slot draws its new run apart from the old one's late frames, and
// the slot shows one run, the one it draws (`drawn`, ./state.ts).
//
// ==========================================================================

import type { Path } from "@nustackdev/ui-core";
import { nodeAt, pathKey, useChildren, useNodeSelect } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import type { SlotId } from "./id";

/** The segment every Slot node hangs under, below the shell. */
export const SLOTS = "slots";

/** The segment every slot's drawn UI hangs under, below the shell. */
export const UI = "ui";

/** The Slot node of `slot`. */
export function slotPath(shell: Path, slot: SlotId): Path {
	return [...shell, SLOTS, slot];
}

/** Where everything slot `slot` draws lives, every run's. */
export function slotUiPath(shell: Path, slot: SlotId): Path {
	return [...shell, UI, slot];
}

/** Where everything run `run` draws in slot `slot` lives. */
export function runUiPath(shell: Path, slot: SlotId, run: string): Path {
	return [...slotUiPath(shell, slot), run];
}

/** Where node `id` draws in slot `slot`'s run `run`: the PlaneRef for the plane, a cell's UI for a cell. */
export function uiPath(shell: Path, slot: SlotId, run: string, id: string): Path {
	return [...runUiPath(shell, slot, run), id];
}

/** The run slot `slot` draws, outside render. "" for none yet. */
export function drawnRun(shell: Path, slot: SlotId): string {
	return (nodeAt(slotPath(shell, slot))?.props.drawn as string | undefined) ?? "";
}

/** The run slot `slot` draws. "" for none yet. */
export function useDrawnRun(shell: Path, slot: SlotId): string {
	return useNodeSelect(slotPath(shell, slot), (n) => (n?.props.drawn as string | undefined) ?? "");
}

/** Where node `id` draws in the run slot `slot` draws, stable while it does not move. */
export function useUiPath(shell: Path, slot: SlotId, id: string): Path {
	const run = useDrawnRun(shell, slot);
	const key = pathKey(shell);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	return useMemo(() => uiPath(shell, slot, run, id), [key, slot, run, id]);
}

/** Whether anything drew at `path`. False means nothing landed there (yet). */
export function useDrew(path: Path): boolean {
	return useChildren(path).length > 0;
}

/** The Slot node of `slot`, stable while the shell's path is the same by value. */
export function useSlotPath(shell: Path, slot: SlotId): Path {
	const key = pathKey(shell);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	return useMemo(() => slotPath(shell, slot), [key, slot]);
}
