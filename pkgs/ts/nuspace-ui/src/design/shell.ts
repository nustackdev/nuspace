// Shell class recipes.
//
// The shell is the frame the two regions hang inside: the sidebar on the left,
// the stage claiming the rest, both on one ground. It owns only the frame:
// how the window splits, the gaps, and the frame around each pane.
//
// The window has no chrome of its own. The connection dot and the theme flip
// sit in the sidebar footer. Folded, the sidebar is its rail (./sidebar.ts).
//
// Afterglow (the kit's `accent`) shows only as a line on the resize edge that
// is hovered or dragged.
//
// Colors resolve to kit L2/L4 semantic names or the nuspace-* frame roles
// in ./theme.css. No raw hex. Spacing is the 4px grid.
//
// Source docs (do not paraphrase without re-reading):
//   go/projects/nustackdev/design/space-radius.md   §1 grid, §4 row heights
//   go/projects/nustackdev/design/palette.md        §2.2 text tiers

import { cn } from "@nustackdev/ui-kit";
import { docPageSurface } from "./document";

/* ============================== The frame ================================ */

/**
 * The window: one stage, `ground-deep` (the kit's `bg-sunken`) behind
 * everything, the sidebar and the stage alike. Owns the viewport height so
 * every region inside can go flex. Its one child is the kit split that puts
 * the sidebar and the stage side by side (shell/Shell.tsx).
 */
export const shellRoot = "relative flex h-screen bg-bg-sunken text-text-primary";

/**
 * A kit split panel one region sits in: the sidebar, the stage.
 * The kit sizes it; the region fills it.
 */
export const shellSlot = "flex min-h-0";

/**
 * The sidebar's split panel: a named group, because the kit sets its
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

/** Behind the open overlay: the kit's scrim over the rail and the stage; a click closes. */
export const shellScrim = "fixed inset-0 z-30 bg-bg-overlay";

/**
 * The split's border in a narrow window: the same kit hairline, so the rail
 * keeps its right edge as it does folded by hand in a wide window, but
 * nothing to drag: no pointer, no hover line.
 */
export const shellSplitHandleNarrow = "pointer-events-none";

/**
 * The kit split handle between the sidebar and the stage, as the kit
 * draws it: a `line-subtle` hairline, the afterglow line on hover and while
 * dragging. The shell is flat, so this line is the sidebar's edge.
 */
export const shellSplitHandle = "";

/** Everything right of the sidebar. */
export const shellStage = "group/stage relative flex min-h-0 min-w-0 flex-1";

/**
 * The stage's split panel: positioned, and its own stacking layer, so what
 * stacks inside the stage stays inside it.
 */
export const shellStageSlot = cn(shellSlot, "relative isolate");

/* ============================== Chrome =================================== */

/**
 * Every strip of window chrome: the sidebar's header and footer, the rail's
 * head, the pane's header. One height (`h-chrome`), so the
 * bars across the top line up by construction. Each bar adds its own gap and
 * side pads; the pads put its first and last glyph on the region's own lines
 * (the sidebar's icon lane and shortcut column, a pane's 10px title inset).
 */
export const chromeBar = "flex h-chrome shrink-0 items-center";

/**
 * A button in any chrome bar, on a kit `IconButton ghost sm`: 28px, a 16px
 * glyph, so its glyph sits 6px in from the button's edge.
 */
export const chromeButton = "size-7 [&_svg]:size-4";

/* ========================= The stage ========================= */

/** The stage: flat, edge to edge, the pane's own fill. No gaps, no radius. */
export const stageArea = "relative flex min-h-0 min-w-0 flex-1 bg-nuspace-pane";

/** The one pane on the stage: all of it. */
export const stageOne = "relative flex min-h-0 min-w-0 flex-1";

/**
 * A pane: flat, no border and no radius, the `ground-raised` fill.
 *
 * A size container, both ways: the air under a page's last block is a third
 * of the pane's height (tokens.css `--spacing-doc-tail`).
 */
export const shellPane = cn(
	"group/pane [container-type:size] relative flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden",
	"bg-nuspace-pane",
);

/**
 * The page's scroll host for the viewer skeleton the shell draws while it
 * boots. It takes a pane body's top and bottom frame (`paneBody`), so the
 * skeleton's first block sits where a landed page's will.
 */
export const shellPanePage = cn(docPageSurface, "bg-transparent py-doc-pad-y");

/* ============================== States =================================== */

/** A region the tree does not hold: the kit's `EmptyState`, filling the stage. */
export const shellMissing = "min-h-0 flex-1";

/* ========================== Keyboard shortcuts ========================== */

/*
 * The shortcuts sheet (../shell/KeysDialog.tsx): a kit `Dialog lg`, its groups
 * in two columns that never split a group, scrolling inside the dialog when
 * the window is short. A line is its action on the left in secondary text and
 * its keys on the right as kit `Shortcut` caps, "or" between alternatives.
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
