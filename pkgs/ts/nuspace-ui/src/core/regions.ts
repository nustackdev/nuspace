// Finding a region in the tree.
//
// The shell's two regions are nodes like any other, and what identifies one is
// its type -- "SidebarRef", "ShellRef" -- exactly the way nudle's router finds
// its planes by type rather than by a slot name the shell would have to agree
// with in a second place. The wire type is already the contract both sides
// keep; a slot name would be a second one.
//
// The regions sit at the top of the tree, so the search reads the root's
// children and wakes only when they move. First match in write order wins;
// there is one of each.

import type { Path, TreeNode } from "@nustackdev/ui-core";
import { tree, useNodeSelect } from "@nustackdev/ui-kit";
import { useMemo } from "react";

const ROOT: Path = [];

function findOfType(root: TreeNode | null, type: string): string {
	for (const [segment, child] of root?.children ?? []) if (child.type === type) return segment;
	return "";
}

/** Where the one node of `type` lives now, or null. Not a hook: for a handler. */
export function typePath(type: string): Path | null {
	const found = findOfType(tree.root, type);
	return found ? [found] : null;
}

/**
 * Where the one node of `type` lives, or null. Re-renders when a region
 * comes or goes, never on a change inside one.
 */
export function useTypePath(type: string): Path | null {
	const found = useNodeSelect(ROOT, (n) => findOfType(n, type), "children");
	return useMemo(() => (found ? [found] : null), [found]);
}

/**
 * How long the boot may take before the shell says it is booting. A first
 * start compiles python and can run ten seconds; past this a skeleton alone
 * reads as stuck. Waited out with the kit's `useAfter`.
 */
export const BOOTING_DELAY_MS = 5000;

/** Whether anything has landed yet. What tells "empty" from "not yet". */
export function useBooted(): boolean {
	return useNodeSelect(ROOT, (n) => (n?.children.size ?? 0) > 0, "children");
}
