// ============================== THE SEAM ==================================
//
// Where a slot and what it draws live in the tree, and it is the ONE place
// that knows. `nuspace/web/tab/rooting.py` is the other half.
//
//     <shell> / slots / <slot>          the Slot node: plane, trail, fallback
//     <shell> / ui / <slot> / <plane>   the PlaneRef, drawn by the plane's prog
//     <shell> / ui / <slot> / <cell>    each cell's drawn UI, its own prog's
//
// Ids are unique across the space, so a plane id never collides with a cell
// id under one slot, and the PlaneRef finds each child's UI beside its own
// node. Under the slot, not the plane: each slot owns its run, so two slots
// on one plane draw apart and never over each other.
//
// ==========================================================================

import type { Path } from "@nustackdev/ui-core";
import { pathKey, useChildren } from "@nustackdev/ui-kit";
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

/** Where everything slot `slot` draws lives. */
export function slotUiPath(shell: Path, slot: SlotId): Path {
	return [...shell, UI, slot];
}

/** Where node `id` draws in slot `slot`: the PlaneRef for the plane, a cell's UI for a cell. */
export function uiPath(shell: Path, slot: SlotId, id: string): Path {
	return [...slotUiPath(shell, slot), id];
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
