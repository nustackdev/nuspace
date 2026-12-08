// ============================== THE SEAM ==================================
//
// Where a cell's ui lives in the tree, and it is the ONE place that knows.
//
// ## What this replaces
//
// A cell used to carry a `fields` list: the server statically walked the
// cell's term looking for refs whose segment was a literal string with the
// cell prefix on it, wrote what it found to kv as json, and the browser
// read it back and built a slice per entry. Anything computed was silently
// skipped, so a dynamic ref never appeared at all.
//
// None of that exists now. A cell's refs are re-rooted under the pane and
// the cell they belong to, and the first write to one autovivifies it. So
// a cell's ui is simply the subtree at the cell's own address, and
// rendering it is `NodeView` on that path -- the same call the shell makes
// for a surface.
//
// ## The address, in one place
//
//     <the ViewerRef node> / cells / <pane id> / <cell id> / ...the cell's refs
//
// Under the pane, not the plane: each pane owns its run, so two panes on one
// plane draw apart and never over each other (../../pane/id.ts).
//
// `nuspace/web/ui/utils.py` is the other half of it and nothing else on either
// side spells it out. Moving it here without moving it there is the one way to
// break drawing.
//
// ==========================================================================

import type { Path } from "@nustackdev/ui-core";
import { useChildren } from "@nustackdev/ui-kit";

/** The segment every cell hangs under. */
export const CELLS = "cells";

/** Where every cell's refs of one pane live: the plane as that pane drew it. */
export function paneUiPath(stagePath: Path, paneId: string): Path {
	return [...stagePath, CELLS, paneId];
}

/** Where one cell's refs live in one pane, relative to the ViewerRef node. */
export function cellUiPath(stagePath: Path, paneId: string, cellId: string): Path {
	return [...paneUiPath(stagePath, paneId), cellId];
}

/**
 * The kv prefix a cell's own program writes under in one pane, as text.
 *
 * A string and not a path because this is the spelling that goes into python
 * source, where it is a ref chain typed by hand. It names the pane too: the
 * same cell draws apart in each pane showing its plane, so a cell has no one
 * prefix of its own. The gutter's copy button hands out the bare id instead
 * -- that is what every op on the wire is keyed by -- so this is currently
 * the assumption's one written form and nothing else.
 */
export function cellPrefix(paneId: string, cellId: string): string {
	return `${CELLS}.${paneId}.${cellId}`;
}

/** Whether a cell mounted any ui at all. False means it runs headless. */
export function useCellHasUi(uiPath: Path): boolean {
	return useChildren(uiPath).length > 0;
}
