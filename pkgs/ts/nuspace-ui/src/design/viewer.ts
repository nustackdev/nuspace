// Viewer class recipes: its frame, the header across its top, and its body.
//
// The header is shell chrome, not document: it stays put while the
// Cell under it scrolls in the body. About 34px, the Cell's trail on the left,
// each crumb a Cell's icon and name, the actions on the right. No line under
// it: the header and the body share one surface, the frame's top air keeps
// them apart.
//
// Source docs (do not paraphrase without re-reading):
//   go/projects/nustackdev/design/systems/kit/space-radius.md   §4 row heights
//   go/projects/nustackdev/design/systems/kit/palette.md        text

import { cn } from "@softstone/ui";
import { chromeBar } from "./shell";

/**
 * The frame: flat, no border and no radius, the `ground-raised` fill.
 *
 * A size container, both ways: the air under a page's last block is a third
 * of the Viewer's height (tokens.css `--spacing-doc-tail`).
 *
 * One that was asked for while it shows already flashes (`data-flash`,
 * ../viewer/reveal.ts): the focus ring's outline, inside its edge, fading in
 * and out.
 */
export const viewerFrame = cn(
	"[container-type:size] relative flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden",
	"bg-nuspace-viewer outline-2 -outline-offset-2 outline-transparent outline-solid",
	"transition-[outline-color] duration-300 motion-reduce:transition-none data-[flash]:outline-ring",
);

/**
 * The header. The title
 * starts 10px in, and the last action's glyph ends 10px in (4px pad plus the
 * chrome button's 6px).
 */
export const viewerHeader = cn(chromeBar, "gap-1.5 pr-1 pl-2.5");

/**
 * The header's trail: the Cells above this one, then its own name, on the
 * softstone's breadcrumb, each crumb led by its Cell's icon (softstone's icon slot,
 * 16px, never shrinking). One line, filling the header up to its actions.
 */
export const viewerCrumbs = "min-w-0 flex-1";

export const viewerCrumbList = "min-w-0 flex-nowrap gap-1";

/**
 * A parent's crumb, and the `...` for the ones collapsed. They give way
 * first when the Viewer is narrow, so the Cell's own name is the last to
 * truncate.
 */
export const viewerCrumbParent = "min-w-0 shrink-[8]";

/** A parent's link. Muted like an unfocused title, up a tier on hover. */
export const viewerCrumbLink = "block truncate text-sm text-text-muted hover:text-text-primary";

export const viewerCrumbSep = "shrink-0";

/** The Cell's own crumb, the last one: its icon, then its name. */
export const viewerCrumbHere = "min-w-0";

/** The Cell's own name: `ink-1` and a step heavier than the parents. */
export const viewerHeaderTitle =
	"block min-w-0 select-none truncate text-sm font-medium text-text-primary";

/**
 * The Cell's own name, on softstone's `BreadcrumbPage`: plain crumb text, not
 * a control. Its face is
 * `viewerHeaderTitle`'s; this only lets it truncate.
 */
export const viewerHeaderName = "flex min-w-0";

/** The header's actions, always shown. */
export const viewerHeaderActions = "flex shrink-0 items-center gap-0.5";

/**
 * The body: softstone's `ScrollArea`, vertical only, under the header and
 * filling the rest of the Viewer. The whole shell scrolls on softstone's overlay
 * bars.
 */
export const viewerBodyScroll = "min-h-0 flex-1";

/**
 * The body's viewport. A wheel that reaches the page's end stays in it. Radix
 * wraps the content in a box of its own; it is made a flex column at least the
 * body's height, so the page's tail and its click to write reach the bottom.
 */
export const viewerBodyViewport =
	"overscroll-y-contain [&>div]:flex! [&>div]:min-h-full [&>div]:flex-col";

/**
 * What the body scrolls: the page, inside the Viewer's frame: 20 on top and
 * bottom (`--spacing-doc-pad-y`), none at the sides. There the grid's own
 * gutters are the frame, their outer 4 of air the gap to the Viewer's edge
 * ("Page grid", tokens.css). What covers the bottom of the Viewer
 * (`--tray-bottom`) is added there, so the end scrolls clear of it.
 */
export const viewerBody = cn(
	"relative flex min-w-0 flex-1 flex-col pt-doc-pad-y font-display text-text-primary",
	"pb-[calc(var(--spacing-doc-pad-y)_+_var(--tray-bottom,0px))]",
);
