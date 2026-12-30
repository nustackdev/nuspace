// Shell class recipes.
//
// The shell is the frame the two regions hang inside: the sidebar on the left,
// the stage claiming the rest, both on one ground. It owns only the frame:
// how the window splits, and the gaps. The frame around a Viewer is ./viewer.ts.
//
// The window has no chrome of its own. The connection dot and the theme flip
// sit in the sidebar footer. Folded, the sidebar is its rail (./sidebar.ts).
//
// Afterglow (softstone's `accent`) shows only as a line on the resize edge that
// is hovered or dragged.
//
// Colors resolve to softstone L2/L4 semantic names or the nuspace-* frame roles
// in ./theme.css. No raw hex. Spacing is the 4px grid.
//
// Source docs (do not paraphrase without re-reading):
//   go/projects/nustackdev/design/systems/kit/space-radius.md   §1 grid, §4 row heights
//   go/projects/nustackdev/design/systems/kit/palette.md        text

import { cn } from "@softstone/ui";

/* ============================== The frame ================================ */

/**
 * The window: one stage, `ground-deep` (softstone's `bg-sunken`) behind
 * everything, the sidebar and the stage alike. Owns the viewport height so
 * every region inside can go flex. Its one child is the softstone split that puts
 * the sidebar and the stage side by side (shell/Shell.tsx).
 */
export const shellRoot = "relative flex h-screen bg-bg-sunken text-text-primary";

/**
 * A softstone split panel one region sits in: the sidebar, the stage.
 * Softstone sizes it; the region fills it.
 */
export const shellSlot = "flex min-h-0";

/**
 * The sidebar's split panel: a named group, because softstone sets its
 * `data-state` (expanded / collapsed) on every frame of a drag, so what the
 * panel shows follows the fold live and never lags a drag.
 */
export const shellSideSlot = cn(shellSlot, "group/side");

/** The open sidebar in its panel: gone while the panel is folded. */
export const shellSideOpen = "flex min-h-0 min-w-0 flex-1 group-data-[state=collapsed]/side:hidden";

/** The rail in the sidebar's panel: there only while the panel is folded. */
export const shellSideRail = "hidden min-h-0 flex-1 group-data-[state=collapsed]/side:flex";

/*
 * A narrow window (../sidebar/collapse.ts `SIDEBAR_NARROW_PX`): no room for
 * the sidebar beside the stage. The panel is the rail whatever the split
 * holds, and the sidebar opens over the stage, a modal surface: the scrim
 * behind it, the modal shadow, `line` on its edge. It keeps the sidebar's
 * own ground, since it is the sidebar, only lifted. The split's sizes are
 * left as they are, for a wide window to have back.
 */

/**
 * The sidebar's panel in a narrow window, as an inline style over the
 * split's: the rail's width (`SIDEBAR_RAIL_PX`, passed in: ./sidebar.ts
 * imports this file, so this one cannot import it back), fixed, whatever
 * share the split gives it.
 */
export function shellSideNarrowStyle(rail: number): {
	flex: string;
	minWidth: number;
	maxWidth: number;
} {
	return { flex: `0 0 ${rail}px`, minWidth: rail, maxWidth: rail };
}

/** The rail in a narrow window: always there. */
export const shellSideNarrowRail = "flex min-h-0 flex-1";

/**
 * The open sidebar in a narrow window: over the stage from the window's left
 * edge, the sidebar's default width (`style`), never wider than the window
 * leaves beside a rail's width. Closed, gone, still mounted.
 */
export function shellSideOverlay(open: boolean): string {
	return open
		? cn(
				"fixed inset-y-0 left-0 z-40 flex min-h-0 max-w-[calc(100vw-3rem)]",
				"border-r border-border-default bg-bg-sunken shadow-modal",
			)
		: "hidden";
}

/** Behind the open overlay: softstone's scrim over the rail and the stage; a click closes. */
export const shellScrim = "fixed inset-0 z-30 bg-bg-overlay";

/**
 * The split's border in a narrow window: the same softstone hairline, so the rail
 * keeps its right edge as it does folded by hand in a wide window, but
 * nothing to drag: no pointer, no hover line.
 */
export const shellSplitHandleNarrow = "pointer-events-none";

/** Everything right of the sidebar. */
export const shellStage = "relative flex min-h-0 min-w-0 flex-1";

/**
 * What the tray covers of the stage: from the right, the window at the side,
 * and from the bottom, those at the bottom. Each surface says what it does with
 * the first (`stageFill`, ./desk.ts `deskColumns`), and the body of every Viewer ends above the second.
 */
export function shellStageInset(right: number, bottom: number): Record<string, string> {
	return { "--tray-inset": `${right}px`, "--tray-bottom": `${bottom}px` };
}

/** Around a Viewer that fills the stage, drawing nothing: its Page keeps clear of the tray's side. */
export const stageFill = "contents [--page-inset:var(--tray-inset,0px)]";

/**
 * The stage's split panel: positioned, and its own stacking layer, so what
 * stacks inside the stage stays inside it.
 */
export const shellStageSlot = cn(shellSlot, "relative isolate");

/* ============================== Chrome =================================== */

/**
 * Every strip of window chrome: the sidebar's header and footer, the rail's
 * head, the Viewer's header. One height (`h-chrome`), so the
 * bars across the top line up by construction. Each bar adds its own gap and
 * side pads; the pads put its first and last glyph on the region's own lines
 * (the sidebar's icon lane and shortcut column, a Viewer's 10px title inset).
 */
export const chromeBar = "flex h-chrome shrink-0 items-center";

/**
 * A button in any chrome bar, on a softstone `IconButton ghost sm`: 28px, a 16px
 * glyph, so its glyph sits 6px in from the button's edge.
 */
export const chromeButton = "size-7 [&_svg]:size-4";

/* ========================== Keyboard shortcuts ========================== */

/*
 * The shortcuts sheet (../shell/KeysDialog.tsx): a softstone `Dialog lg`, its groups
 * in two columns that never split a group, scrolling inside the dialog when
 * the window is short. A line is its action on the left in secondary text and
 * its keys on the right as softstone `Shortcut` caps, "or" between alternatives.
 */

/** The dialog: its content scrolls, so the header stays put. */
export const keysDialog = "max-h-[85vh] grid-rows-[auto_minmax(0,1fr)]";

export const keysBody = "-mx-2 columns-1 gap-8 overflow-y-auto px-2 sm:columns-2";

/** One group: never split across the two columns. */
export const keysGroup = "mb-5 break-inside-avoid";

export const keysGroupTitle = "mb-1.5 text-xs font-medium text-text-muted";

export const keysRow = "flex min-h-7 items-center justify-between gap-4";

export const keysDoes = "min-w-0 truncate text-sm text-text-secondary";

export const keysKeys = "flex shrink-0 items-center gap-1.5";

export const keysOr = "text-xs text-text-muted";
