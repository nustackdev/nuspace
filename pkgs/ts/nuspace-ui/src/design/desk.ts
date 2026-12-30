// Desk class recipes: a desk on the stage, its columns and panes, the handles
// between them, and where a drop on the stage lands.

import { cn, splitHandleClasses } from "@nustackdev/ui-kit";
import { chromeBar } from "./shell";

/**
 * The stage: flat, edge to edge, the panes' own fill. No gaps, no
 * radius: panes meet on hairlines, and a pane cut by the window edge reads
 * like any app window, not a card sliced in half.
 */
export const stageArea = "relative flex min-h-0 min-w-0 flex-1 bg-nuspace-viewer";

/**
 * A desk on the stage: its header across the top, the stage under it.
 * Only a desk route has one; one Cell by itself is the stage alone.
 */
export const deskFrame = "flex min-h-0 min-w-0 flex-1 flex-col bg-nuspace-viewer";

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
 * A new column at the end is a drop on the last pane's right edge.
 */
export const deskColumns = "relative flex h-full";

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
 * A pane: its share of the column's height, set inline as flex grow. Holds the
 * share resize handle under it. Which one has the focus shows in its name
 * alone, never on an edge: the names of the others are a tier back.
 */
export const deskPane = cn(
	"relative flex min-h-0 basis-0",
	"[&:not([data-focused])_[data-drag-title]]:font-normal",
	"[&:not([data-focused])_[data-drag-title]]:text-text-muted",
);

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
 * the half of a pane for one stacked there or for a Cell alone made a strip.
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

/** One Cell on the whole stage. Holds its drop region. */
export const stageOne = "relative flex min-h-0 min-w-0 flex-1";

/** An empty desk: the kit's `EmptyState`, filling the stage. */
export const deskEmpty = "min-h-0 flex-1";

/**
 * A drag over an empty desk: the drop region over the whole desk, on the
 * stage's edges, saying "Pin".
 */
export const deskEmptyAim = cn(deskDropRegion, "inset-0");
