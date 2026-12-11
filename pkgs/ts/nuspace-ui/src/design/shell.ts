// Shell class recipes.
//
// The shell is the frame the two regions hang inside: the sidebar on the left,
// the stage claiming the rest, both on one ground. It owns only the frame:
// how the window splits, the gaps, and the frame around each pane.
//
// The window has no chrome of its own. The connection dot and the theme flip
// sit in the sidebar footer. Folded, the sidebar is its rail (./sidebar.ts).
//
// Afterglow (the kit's `accent`) shows only on a drop target, as the region
// the drop makes, and as a line on a resize edge that is hovered or dragged.
//
// Colors resolve to kit L2/L4 semantic names or the nuspace-* frame roles
// in ./theme.css. No raw hex. Spacing is the 4px grid, except the 6px gaps
// and desk edges the shell spec sets.
//
// Source docs (do not paraphrase without re-reading):
//   go/projects/nustackdev/design/space-radius.md   §1 grid, §4 row heights
//   go/projects/nustackdev/design/palette.md        §2.2 text tiers

import { cn, splitHandleClasses } from "@nustackdev/ui-kit";
import { docPlaneSurface } from "./document";

/* ============================== The frame ================================ */

/**
 * The window: one stage, `ground-deep` (the kit's `bg-sunken`) behind
 * everything, the sidebar and the desk alike. Owns the viewport height so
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
 * the sidebar beside the desk. The panel is the rail whatever the split
 * holds, and the sidebar opens over the desk, a modal surface: the scrim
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
 * The open sidebar in a narrow window: over the desk from the window's left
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

/** Behind the open overlay: the kit's scrim over the rail and the desk; a click closes. */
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
 * The stage's style while the tray's docked panes cover part of it: the
 * side panel's reach from the right (its width and gutter) as
 * `--tray-inset`, which the plane moves clear of and the desk's row pads its
 * end by; the bottom panes' reach from the bottom as `--tray-bottom`, which
 * every pane body pads its bottom by. Nothing while neither shows.
 */
export function shellStageInset(inset: number, bottom = 0): Record<string, string> | undefined {
	if (inset <= 0 && bottom <= 0) return undefined;
	const style: Record<string, string> = {};
	if (inset > 0) style["--tray-inset"] = `${inset}px`;
	if (bottom > 0) style["--tray-bottom"] = `${bottom}px`;
	return style;
}

/**
 * The stage's split panel: positioned, and its own stacking layer, so what
 * stacks inside the stage stays inside it.
 */
export const shellStageSlot = cn(shellSlot, "relative isolate");

/**
 * The tray's layer over the whole window (the kit's `TrayStack`, at the
 * shell's root): over the sidebar and the stage, under the narrow sidebar's
 * scrim (30) and overlay (40) and every menu, dialog and toast.
 */
export const shellTrayLayer = "z-20";

/* ============================== Chrome =================================== */

/**
 * Every strip of window chrome: the sidebar's header and footer, the rail's
 * head, the desk header, every pane header. One height (`h-chrome`), so the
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

/* ========================= The stage and the desk ========================= */

/**
 * The stage: flat, edge to edge, the panes' own fill. No gaps, no
 * radius: panes meet on hairlines, and a pane cut by the window edge reads
 * like any app window, not a card sliced in half.
 */
export const stageArea = "relative flex min-h-0 min-w-0 flex-1 bg-nuspace-pane";

/**
 * A desk on the stage: its header across the top, the stage under it.
 * Only a desk route has one; a solo plane is the stage alone.
 */
export const deskFrame = "flex min-h-0 min-w-0 flex-1 flex-col bg-nuspace-pane";

/**
 * The desk header: the desk's name, close right beside it. As
 * tall as a pane header, on the sidebar's ground (`ground-deep`, the kit's
 * `bg-sunken`), so it reads as the frame and not as a pane, a `line-subtle`
 * hairline under it, the same line the panes meet on.
 */
export const deskHeader = cn(
	chromeBar,
	"gap-1.5 pr-1 pl-2.5",
	"border-b border-border-subtle bg-bg-sunken",
);

/**
 * The desk's name: the focused pane title's type (text-sm, medium, `ink-1`),
 * never wider than half the header. Its close stays the kit's small xs, a
 * quiet mark beside the name, not a chrome button.
 */
export const deskHeaderName =
	"block max-w-[50%] min-w-0 select-none truncate text-sm font-medium text-text-primary";

/**
 * A strip's stage: a size container, so a column's default width is a
 * part of the stage in pure css (`deskColumnWidth`), nothing measured.
 */
export const deskStripArea = cn(stageArea, "@container");

/**
 * A strip's row: the kit's scroll area, sideways only, the stage's full
 * height. Its viewport and content keep a plain flex and full height chain
 * (the kit's horizontal area makes its content a block as tall as the
 * viewport), so Firefox draws it the same as Chrome.
 */
export const deskRow = "min-h-0 min-w-0 flex-1";

/** A strip's row viewport: no wheel past its ends into the page. */
export const deskRowViewport = "overscroll-x-contain";

/**
 * The columns, side by side, edge to edge: the column handle on each one's
 * right is the hairline between them. Nothing shrinks to fit: the row
 * scrolls instead. Holds the drop region, so it scrolls with the columns.
 * A new column at the end is a drop on the last pane's right edge. While
 * the tray's side panel is open over the stage, the row ends that much later
 * (`--tray-inset`, 0 otherwise), so its last column scrolls out from under
 * the panel.
 */
export const deskColumns = "relative flex h-full pr-[var(--tray-inset,0px)]";

/**
 * A column's width, as an inline style value: `null` for the stage's full
 * width (a strip's only column), px when stored, else two thirds of the
 * stage, so a second column shows beside the first.
 */
export function deskColumnWidth(px: number | null | undefined): string | number {
	if (px === null) return "100cqw";
	return px ?? "calc(100cqw * 2 / 3)";
}

/**
 * One column: its panes stacked edge to edge, the share handle between them
 * the hairline. Its width is set inline. The column resize handle sits on
 * its right edge.
 */
export const deskColumn = "relative flex h-full shrink-0 flex-col";

/**
 * A pane's place in its column: its share of the height, set inline as flex
 * grow. Holds the share resize handle under it.
 */
export const deskShare = "relative flex min-h-0 basis-0";

/**
 * A column's resize handle on its right edge: the kit's split handle, its
 * `line-subtle` hairline the line between this column and the next, the
 * kit's 2px afterglow line on hover and while dragging (`data-dragging`).
 */
export function deskColumnHandle(last: boolean): string {
	return cn(
		splitHandleClasses("horizontal"),
		"absolute inset-y-0",
		// On the seam to the next column; the last column's sits just inside
		// it, so the row never scrolls a pixel past its end.
		last ? "right-0" : "-right-px",
	);
}

/** The share resize handle: the hairline under a pane, the same look as the column's. */
export const deskShareHandle = cn(splitHandleClasses("vertical"), "absolute inset-x-0 -bottom-px");

/**
 * Where a drag would land, drawn as the region the drop makes: the half of a
 * column's full height for a new column beside it (every pane stacked in it),
 * the half of a pane for one stacked there or for a plane item made a strip.
 * A light Afterglow wash inside a 1.5px Afterglow line, square like a flat
 * pane, no elevation. Placed inline, on the region's own edges
 * (stage/DropRegion.tsx).
 * Its label is the kit's Badge, centered.
 */
export const deskDropRegion = cn(
	"pointer-events-none absolute z-20 flex items-center justify-center",
	"bg-doc-drop ring-[1.5px] ring-doc-drop-line ring-inset",
);

/**
 * A target that takes no drop, drawn over the pane it points at: a light
 * neutral wash in a dashed muted line, its reason on an outline Badge.
 */
export const deskDropRefused = cn(
	"pointer-events-none absolute z-20 flex items-center justify-center",
	"bg-bg-hover outline-1 -outline-offset-1 outline-dashed outline-text-muted",
);

/**
 * The region gliding from one target to the next. Only once shown: a region
 * that appears is placed, not flown in.
 */
export const deskDropGlide =
	"transition-[left,top,width,height] duration-fast ease-out motion-reduce:transition-none";

/**
 * The one pane of a solo plane or a plane item: the whole stage. Holds
 * its drop region.
 */
export const stageOne = "relative flex min-h-0 min-w-0 flex-1";

/** An empty desk: the kit's `EmptyState`, filling the stage. */
export const deskEmpty = "min-h-0 flex-1";

/**
 * A drag over an empty desk: the drop region over the whole desk, on the
 * stage's edges, saying "Pin".
 */
export const deskEmptyAim = cn(deskDropRegion, "inset-0");

/**
 * One pane on the desk: flat, no border and no radius, the `ground-raised`
 * fill. The handles around it draw its edges. Focus shows in the header's
 * name, never on an edge. An open that finds the pane on screen already
 * flashes it (`data-flash`, ../pane/flash.ts): the focus ring's outline,
 * inside its edge, fading in and out.
 *
 * A size container, both ways: the air under a plane's last cell is a third
 * of the pane's height (tokens.css `--spacing-doc-tail`).
 */
export const shellPane = cn(
	"group/pane [container-type:size] relative flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden",
	"bg-nuspace-pane outline-2 -outline-offset-2 outline-transparent outline-solid",
	"transition-[outline-color] duration-300 motion-reduce:transition-none data-[flash]:outline-ring",
);

/**
 * The plane's scroll host for the viewer skeleton the shell draws while it
 * boots. It takes a pane body's top and bottom frame (`paneBody`), so the
 * skeleton's first cell sits where a landed plane's will.
 */
export const shellPanePlane = cn(docPlaneSurface, "bg-transparent py-doc-pad-y");

/* ============================ Tray panes ============================ */

/*
 * Planes in the tray over the window (../tray/TrayLayer.tsx): the kit's
 * `TrayStack`, a regular pane in each tray. The kit draws the window; the
 * pane fills the tray's body and scrolls itself.
 */

/** A tray's body: the pane fills it, its own scroller inside. */
export const trayBody = "flex flex-col overflow-hidden";

/**
 * The drop mark the kit lays over the tray bar or a tray window a drag
 * hovers (its `TrayDrop` `markClassName`): the desk's drop wash and line
 * (`deskDropRegion`), so every drop target reads alike. Its label is the
 * kit's Badge, as the stage's.
 */
export const trayDropMark = "bg-doc-drop ring-doc-drop-line";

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
