// Pane class recipes: the header across a pane's top, its body, and the
// settings menu off its `...`, a kit dropdown.
//
// The header is shell chrome, not document: it stays put while the page
// under it scrolls in the body. About 34px, the page's trail on the left,
// each crumb a page's icon and name, the actions on the right. No line under it: the header and the
// page share one surface, the frame's top air keeps them apart.
//
// Source docs (do not paraphrase without re-reading):
//   go/projects/nustackdev/design/space-radius.md   §4 row heights
//   go/projects/nustackdev/design/palette.md        §2.2 text tiers

import { cn } from "@nustackdev/ui-kit";
import { chromeBar } from "./shell";

/**
 * The header. The title
 * starts 10px in, and the last action's glyph ends 10px in (4px pad plus the
 * chrome button's 6px).
 */
export const paneHeader = cn(chromeBar, "gap-1.5 pr-1 pl-2.5");

/**
 * The header's trail: the pages above this one, then its own name, on the
 * kit's breadcrumb, each crumb led by its page's icon (the kit's icon slot,
 * 16px, never shrinking). One line, filling the header up to its actions.
 */
export const paneCrumbs = "min-w-0 flex-1";

export const paneCrumbList = "min-w-0 flex-nowrap gap-1";

/**
 * A parent's crumb, and the `...` for the ones collapsed. They give way
 * first when the pane is narrow, so the page's own title is the last to
 * truncate.
 */
export const paneCrumbParent = "min-w-0 shrink-[8]";

/** A parent's link. Muted like an unfocused title, up a tier on hover. */
export const paneCrumbLink = "block truncate text-sm text-text-muted hover:text-text-primary";

export const paneCrumbSep = "shrink-0";

/** The page's own crumb, the last one: its icon, then its name. */
export const paneCrumbHere = "min-w-0";

/**
 * The page's own name, read-only (an inspector or absent pane): `ink-1`
 * and a step heavier on the focused pane, dimmed on the others.
 */
export function paneHeaderTitle(focused: boolean): string {
	return cn(
		"block min-w-0 select-none truncate text-sm",
		focused ? "font-medium text-text-primary" : "font-normal text-text-muted",
	);
}

/**
 * The page's own name, on the kit's `BreadcrumbPage`: plain crumb text, not
 * a control. Its face is
 * `paneHeaderTitle`'s; this only lets it truncate.
 */
export const paneHeaderName = "flex min-w-0";

/**
 * The header's actions: shown on hover, on the focused pane, and while one of
 * them is open or has the keyboard.
 */
export const paneHeaderActions = cn(
	"flex shrink-0 items-center gap-0.5 opacity-0 transition-opacity duration-fast ease-out",
	"group-hover/pane:opacity-100 group-data-focused/pane:opacity-100",
	"focus-within:opacity-100 has-data-[state=open]:opacity-100",
);

/**
 * The body: the kit's `ScrollArea`, vertical only, under the header and
 * filling the rest of the pane. The whole shell scrolls on the kit's overlay
 * bars.
 */
export const paneBodyScroll = "min-h-0 flex-1";

/**
 * The body's viewport. A wheel that reaches the page's end stays in it. Radix
 * wraps the content in a box of its own; it is made a flex column at least the
 * body's height, so the page's tail and its click to write reach the bottom.
 */
export const paneBodyViewport =
	"overscroll-y-contain [&>div]:flex! [&>div]:min-h-full [&>div]:flex-col";

/**
 * What the body scrolls: the page, inside the pane's frame: 20 on top and
 * bottom (`--spacing-doc-pad-y`), none at the sides. There the grid's own
 * gutters are the frame, their outer 4 of air the gap to the pane's edge
 * ("Page grid", tokens.css).
 */
export const paneBody =
	"relative flex min-w-0 flex-1 flex-col py-doc-pad-y font-display text-text-primary";
