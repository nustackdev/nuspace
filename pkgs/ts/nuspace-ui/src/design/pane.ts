// Pane class recipes: the header across a pane's top, its body, and the
// settings menu off its `...`, a kit dropdown.
//
// The header is shell chrome, not document: it stays put while the plane
// under it scrolls in the body. About 34px, the plane's trail on the left,
// each crumb a plane's icon and name, the actions on the right. No line under it: the header and the
// plane share one surface, the frame's top air keeps them apart.
//
// Source docs (do not paraphrase without re-reading):
//   go/projects/nustackdev/design/space-radius.md   §4 row heights
//   go/projects/nustackdev/design/palette.md        §2.2 text tiers

import { cn } from "@nustackdev/ui-kit";
import { chromeBar } from "./shell";

/**
 * The header. The drag handle of its pane (`data-pane-header`). The title
 * starts 10px in, and the last action's glyph ends 10px in (4px pad plus the
 * chrome button's 6px), the same on a desk header.
 */
export const paneHeader = cn(chromeBar, "gap-1.5 pr-1 pl-2.5");

/**
 * What every drag shows under the pointer, a pane header's and a sidebar
 * row's alike: a small chip of the icon and title, like a sidebar row, in
 * place of the browser's snapshot of what was grabbed. Drawn off screen just
 * long enough to be taken.
 */
export const dragChip = cn(
	"pointer-events-none fixed top-0 -left-[1000px] flex h-7 max-w-30 items-center gap-2",
	"rounded-md bg-bg-elevated px-2 text-sm text-text-primary shadow-raised",
	"[&>*:first-child]:mr-0 [&>*:first-child]:shrink-0 [&_svg]:size-4",
);

/**
 * The header's trail: the planes above this one, then its own name, on the
 * kit's breadcrumb, each crumb led by its plane's icon (the kit's icon slot,
 * 16px, never shrinking). One line, filling the header up to its actions.
 */
export const paneCrumbs = "min-w-0 flex-1";

export const paneCrumbList = "min-w-0 flex-nowrap gap-1";

/**
 * A parent's crumb, and the `...` for the ones collapsed. They give way
 * first when the pane is narrow, so the plane's own title is the last to
 * truncate.
 */
export const paneCrumbParent = "min-w-0 shrink-[8]";

/** A parent's link. Muted like an unfocused title, up a tier on hover. */
export const paneCrumbLink = "block truncate text-sm text-text-muted hover:text-text-primary";

export const paneCrumbSep = "shrink-0";

/** The plane's own crumb, the last one: its icon, then its name. */
export const paneCrumbHere = "min-w-0";

/**
 * The plane's own name, read-only (an inspector or absent pane): `ink-1`
 * and a step heavier on the focused pane, dimmed on the others.
 */
export function paneHeaderTitle(focused: boolean): string {
	return cn(
		"block min-w-0 select-none truncate text-sm",
		focused ? "font-medium text-text-primary" : "font-normal text-text-muted",
	);
}

/**
 * The plane's own name, on the kit's `BreadcrumbPage`: plain crumb text, not
 * a control, so it is part of the header's drag surface. Its face is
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
 * bars: the strip's row sideways, each pane's body up and down. A size
 * container, so what the plane draws reads the height it shows (`100cqh`):
 * its rails are that tall (./document.ts `docRail`), its tail a part of it.
 */
export const paneBodyScroll = "min-h-0 flex-1 [container-type:size]";

/** What the body sits in with the drop zones over it (./document.ts `docZones`). */
export const paneBodyFrame = "relative flex min-h-0 flex-1 flex-col";

/**
 * The body's viewport. Vertical only is contained: a wheel that reaches the
 * plane's end stays in it, while a sideways wheel passes on to the strip's
 * row, so the row scrolls from anywhere over a pane. Radix wraps the content
 * in a box of its own; it is made a flex column at least the body's height,
 * so the plane's tail and its click to write reach the bottom.
 */
export const paneBodyViewport =
	"overscroll-y-contain [&>div]:flex! [&>div]:min-h-full [&>div]:flex-col";

/**
 * What the body scrolls: the plane, inside the pane's frame: 20 on top and
 * bottom (`--spacing-doc-pad-y`), none at the sides. There the grid's own
 * gutters are the frame, their outer 4 of air the gap to the pane's edge
 * ("Plane grid", tokens.css).
 */
export const paneBody = cn(
	"relative flex min-w-0 flex-1 flex-col pt-doc-pad-y font-display text-text-primary",
	// The tray's bottom panes' reach (`--tray-bottom`, 0 otherwise) under
	// the frame, so the last cells scroll clear of them.
	"pb-[calc(var(--spacing-doc-pad-y)_+_var(--tray-bottom,0px))]",
);

/**
 * The body of the stage's scroller (a solo plane, a plane item): the plane
 * in it moves clear of the tray's side panel while it is open over the
 * stage (`--tray-inset`, 0 otherwise, handed down as `--plane-inset`; see
 * ./document.ts `docPlaneWidth`).
 */
export const paneBodyInset = cn(paneBody, "[--plane-inset:var(--tray-inset,0px)]");

/** A setting's row, on a kit menu item: label on the left, its switch on the right. */
export const paneMenuRow = "gap-3";

export const paneMenuText = "flex min-w-0 flex-1 flex-col";

export const paneMenuLabel = "text-sm text-text-primary";

export const paneMenuHint = "text-xs text-text-muted";

/** The row's switch only shows the state: the row takes the click. */
export const paneMenuSwitch = "pointer-events-none";

/** A choice setting: its label, then its values side by side under it. */
export const paneMenuChoice = "flex flex-col gap-1.5 px-2 pt-1.5 pb-1";

export const paneMenuChoices = "grid grid-cols-3 gap-1";

/**
 * One value of a choice, a menu item drawn as a small tile: its picture over
 * its name. The picked one keeps a quiet fill and a stronger line, like a
 * selected sidebar row; the others are muted until hovered.
 */
export function paneMenuChoiceItem(on: boolean): string {
	return cn(
		"flex-col justify-center gap-1 rounded-md border px-1 py-1.5 text-xs [&_svg]:text-inherit",
		on
			? "border-border-default bg-doc-active text-text-primary"
			: "border-border-subtle text-text-muted",
	);
}

/** The picture in a width tile: a pane outline and the content's lines in it. */
export const paneMenuWidthPicture = "shrink-0";
