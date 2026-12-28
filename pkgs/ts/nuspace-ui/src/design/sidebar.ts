// Sidebar class recipes + geometry. The sidebar's whole vocabulary.
//
// The sidebar sits on the shell's ground (`ground-deep`, its root) with
// nothing of its own: no fill, no border, its groups apart by spacing only
// (10px). A fixed header and footer, everything between in the kit's
// `ScrollArea`.
//
// Five pieces, one variant each (../sidebar/): the header, the footer, the
// section, the row and the action row. Every row is the same 28px line: an
// icon lane, a truncating label in `ink-2`, and one optional trailing thing
// (a shortcut, a count or a hover action). The kit's state washes: hover is
// `bg-hover`, press and selected `bg-press`, a selected row holds under the
// pointer and presses to `bg-press-strong`. The text never changes hue, it
// steps up to the primary tier. A tree row is the same row, indented.
//
// The lengths are stated once, here, on the 4px grid:
//
// ```
//  |<- 8 + depth*20 ->|<- 20 ->|<- 8 ->| label ... |<- trailing ->|<- 6 ->|
//  |                  |  icon  |       | truncates | shortcut,    |       |
//  |                  |        |       |           | count, action|       |
// ```
//
// Everything resolves to kit L2/L4 semantic names or the nuspace frame roles
// in ./theme.css. No raw hex.
//
// Source docs (do not paraphrase without re-reading):
//   go/projects/nustackdev/design/space-radius.md   §4 row heights, §1 grid
//   go/projects/nustackdev/design/palette.md        §2.2 text tiers, §2.4 wash
//   go/projects/nustackdev/design/motion.md         §3 nav rows
//   go/projects/nustackdev/design/a11y.md           §4 aria, §5 focus ring

import { cn } from "@nustackdev/ui-kit";
import { chromeBar } from "./shell";

/* ============================== Geometry ================================= */

/** Left pad for a row at `depth`, as an inline style (depth is data). */
export function sidebarIndent(depth: number): { paddingLeft: string } {
	return { paddingLeft: `calc(0.5rem + ${depth} * 1.25rem)` };
}

/**
 * A control inside a row or a section title (chevron, `+`, `...`, a section
 * action): the kit's ghost washes (`bg-hover`, `bg-press`), held on press
 * while its menu is open. Washes stack, so a control always climbs from
 * whatever the row shows under it.
 */
const sidebarControlWash = "data-[state=open]:bg-bg-press";

/* ============================== The sidebar ============================== */

/**
 * The sidebar itself, filling the split panel it sits in. The panel owns the
 * width and the fold (../shell/Shell.tsx). No fill: the stage shows.
 */
export const sidebarAside = "relative flex min-w-0 flex-1 flex-col";

/** The scroller between the header and the footer: the kit's `ScrollArea`. */
export const sidebarScroll = "min-h-0 flex-1";

/**
 * Its viewport. Radix pins `overflow-y: scroll` inline, a lane the browser may
 * draw even with nothing to scroll; the kit's overlay bar is the only one we
 * want, so the viewport scrolls only when it must.
 */
export const sidebarScrollViewport = "overflow-y-auto!";

/**
 * The body inside the scroller: the sections, 10px apart, inset 8px from
 * both edges. It holds the focus a click leaves, which shows nowhere.
 */
export const sidebarBody = "flex flex-col gap-2.5 px-2 py-1 outline-hidden";

/* ============================== Header, footer =========================== */

/**
 * The pads both bars share, so their glyphs sit on the rows' lines: 12px
 * plus a chrome button's 6px puts the first glyph on the icon lane (18px in),
 * 8px plus 6px ends the last one on the shortcut column (14px in).
 */
const sidebarBarPad = "gap-0.5 pr-2 pl-3";

/**
 * The fixed top bar, lined up with the panes' headers: the stage is flat and
 * starts at the window's top, so the bar is a header's 34px, and its buttons
 * sit on the headers' center line.
 */
export const sidebarHeader = cn(chromeBar, sidebarBarPad);

/** A header button pushed to the bar's right end. */
export const sidebarHeaderEnd = "ml-auto";

/**
 * NUSPACE next to the collapse button, the "nu" in accent text. Starts on
 * the rows' label line (44px in): 12 + 28 + the bar's 2px gap + 2.
 */
export const sidebarWordmark =
	"ml-0.5 select-none font-semibold text-sm text-text-primary uppercase tracking-wider";
export const sidebarWordmarkNu = "text-accent-text";

/**
 * The fixed bottom bar: links on the left, the window's own state on the
 * right. No rule, on the window's bottom edge like the flat stage.
 */
export const sidebarFooter = cn(chromeBar, sidebarBarPad);

/** The free middle of the bottom bar. */
export const sidebarFooterSpace = "min-w-0 flex-1";

/** The shortcut's kit `Shortcut` after a tooltip's text. */
export const sidebarTooltipHint = "ml-1.5";

/** The connection dot, in a button-sized box a keyboard can reach. */
export const sidebarStatus = cn(
	"flex size-7 shrink-0 items-center justify-center rounded-md",
	"focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring",
);

/* ============================== Rail ===================================== */

/*
 * What the sidebar folds to (../sidebar/SidebarRail.tsx): a 48px column of
 * 28px icon buttons, centered, on the stage like the sidebar. Its toggle sits
 * in a bar as tall as the header, so it stays where the header had it.
 */

/** The rail's width: the size the shell's sidebar panel folds to. */
export const SIDEBAR_RAIL_PX = 48;

/** The rail itself: the whole of the folded sidebar panel, `SIDEBAR_RAIL_PX` wide. */
export const sidebarRail = "flex w-12 shrink-0 flex-col";

/** The rail's top bar: just the toggle, on the header's line (`sidebarHeader`). */
export const sidebarRailHead = cn(chromeBar, "justify-center");

/** The rail's scroller, down to the window's bottom edge like the flat stage. */
export const sidebarRailScroll = "min-h-0 flex-1";

/** The icons, one column, a hairline apart like the sidebar's rows. */
export const sidebarRailBody = "flex flex-col items-center gap-px py-1";

/** Between the groups (nav, pages): a short hairline, 8px of room each side. */
export const sidebarRailDivider = "my-2 h-px w-5 shrink-0 border-0 bg-border-subtle";

/** One icon: a row's look squeezed to its icon, the same selected fill. */
export function sidebarRailItem(selected: boolean): string {
	return cn(
		"text-text-muted hover:text-text-primary",
		selected
			? "bg-bg-press text-text-primary active:bg-bg-press-strong"
			: "hover:bg-bg-hover active:bg-bg-press",
	);
}

/* ============================== Section ================================== */

/** One section: an optional title line over its body, a hairline apart like its rows. */
export const sidebarSection = "flex shrink-0 flex-col gap-px";

/**
 * The title line, built like a row: the same 28px item, radius, padding and
 * hover fill, so a title reads as one more item and its actions sit in it as
 * a row's do. Only its text says heading.
 */
export const sidebarSectionHead = cn(
	"group/section relative flex h-7 shrink-0 items-center gap-1 rounded-md pr-1.5",
	"transition-colors duration-fast ease-out",
	"hover:bg-bg-hover has-[>button[aria-expanded]:active]:bg-bg-press",
);

/**
 * The title itself, filling the item: the label a size down and one tier
 * back, at the row's left padding. A button when it folds the section, so
 * the whole item folds it.
 */
export const sidebarSectionTitle = cn(
	"flex h-full min-w-0 flex-1 items-center gap-1 rounded-md pl-2 text-left",
	"select-none text-sm font-medium text-text-muted",
	"focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset",
);

/** A title that is a button: the text a step up while the item is hovered. */
export const sidebarSectionTitleButton = "group-hover/section:text-text-secondary";

export const sidebarSectionLabel = "truncate";

/** The fold chevron after the title, shown while the title line is hovered. */
export function sidebarSectionChevron(open: boolean): string {
	return cn(
		"size-3 shrink-0 transition-[opacity,transform] duration-fast ease-out",
		"opacity-0 group-hover/section:opacity-100",
		open && "rotate-90",
	);
}

/** The count after the title. */
export const sidebarSectionCount = "shrink-0 select-none text-sm text-text-muted tabular-nums";

/**
 * The right actions, on the rows' right edge, each shown while the title line
 * is hovered, one of them has keyboard focus or a menu open. Hidden, they
 * take no room, so a long title runs the full line until then.
 */
export const sidebarSectionActions = cn(
	"flex w-0 shrink-0 items-center gap-px overflow-hidden",
	"*:opacity-0 *:transition-opacity *:duration-fast *:ease-out",
	"group-hover/section:w-auto group-hover/section:*:opacity-100",
	"has-focus-visible:w-auto has-focus-visible:*:opacity-100",
	"[&:has([data-state=open])]:w-auto [&:has([data-state=open])]:*:opacity-100",
);

/**
 * A section action, on a kit `IconButton ghost xs`: a row action's look and
 * size, since the title line is an item like a row.
 */
export const sidebarSectionAction = sidebarControlWash;

/** Rows a hairline apart, so two fills never merge. */
export const sidebarRows = "flex flex-col gap-px";

/* ============================== Row ====================================== */

/**
 * The row. This is what paints hover and selection, not the link inside it,
 * so the wash spans the whole line. Kit states: `bg-hover` on hover,
 * `bg-press` on press and while selected; a selected row holds under the
 * pointer and presses to `bg-press-strong`.
 */
export function sidebarRow(selected: boolean, inset = false): string {
	return cn(
		"group/row relative flex h-7 items-center rounded-md pr-1.5",
		inset && "pl-2",
		"text-lg text-text-secondary hover:text-text-primary",
		"transition-colors duration-fast ease-out",
		// Offset 0: the kit's 2px offset gets clipped by the scroller.
		"focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-0",
		selected
			? "bg-bg-press text-text-primary active:bg-bg-press-strong"
			: "hover:bg-bg-hover active:bg-bg-press",
	);
}

/**
 * The icon lane: one grid cell, so a tree row's icon and its fold chevron
 * stack and swap in place. It is also the `lane` group, so the icon hears
 * when the chevron next to it has keyboard focus. It sizes no glyph: an
 * icon is `sidebarIcon`'s 16px, a control in it keeps the kit's xs 12px.
 */
export const sidebarLane = cn(
	"group/lane mr-2 grid w-5 shrink-0 place-items-center *:[grid-area:1/1]",
	"text-text-muted",
);

/*
 * The swap, in CSS only: at rest a tree row shows its icon; hovered, or with
 * it or its chevron keyboard focused, the chevron instead.
 */
const ICON_OUT =
	"group-hover/row:opacity-0 group-focus-visible/row:opacity-0 group-has-focus-visible/lane:opacity-0";
const CHEVRON_IN =
	"group-hover/row:opacity-100 group-focus-visible/row:opacity-100 focus-visible:opacity-100";

/**
 * A row's icon. Not a control: it takes no pointer, so at opacity 0 (on top
 * of the chevron) it never catches the chevron's click.
 */
export function sidebarIcon(swap: boolean): string {
	return cn(
		"pointer-events-none size-4 shrink-0 text-text-muted",
		"transition-opacity duration-fast ease-out",
		swap && ICON_OUT,
	);
}

/** The fold chevron as a control, on a kit `IconButton ghost xs`, hidden at rest. */
export function sidebarTwisty(swap: boolean): string {
	return cn(
		sidebarControlWash,
		"opacity-0 transition-[opacity,background-color,color] duration-fast ease-out",
		swap && CHEVRON_IN,
	);
}

/** The chevron glyph: right when folded, down when open. */
export function sidebarChevron(open: boolean): string {
	return cn("transition-transform duration-fast ease-out", open && "rotate-90");
}

/**
 * The label on a link row, on top of a kit `NavLink`: a real anchor, but the
 * row paints the look, so all of NavLink's washes are zeroed.
 */
export const sidebarLink = cn(
	"h-full min-w-0 flex-1 gap-0 px-0",
	"text-lg font-normal text-text-secondary",
	"bg-transparent hover:bg-transparent active:bg-transparent hover:text-text-primary group-hover/row:text-text-primary",
	"aria-[current=page]:bg-transparent aria-[current=page]:font-normal aria-[current=page]:text-text-primary",
	"data-[active=true]:bg-transparent data-[active=true]:font-normal data-[active=true]:text-text-primary",
	"focus-visible:ring-offset-0",
);

/** The label on a row that is not a link. */
export const sidebarLabel = "flex h-full min-w-0 flex-1 cursor-default select-none items-center";

export const sidebarTitle = "min-w-0 flex-1 truncate";

/** Placeholder for a row with no name yet: one tier back. */
export const sidebarTitleEmpty = cn(sidebarTitle, "text-text-muted");

/** A trailing shortcut or count: always shown, at the row's end. */
export const sidebarTrailing = "ml-2 shrink-0";

export const sidebarCount = cn(sidebarTrailing, "select-none text-sm text-text-muted tabular-nums");

/**
 * The trailing hover actions (one or a few buttons). No width at rest, so a
 * title runs to the row's end; their own width while shown, by hover, by
 * keyboard focus on the row or in it, and while a menu one opened is open.
 * Hidden is `w-0`, not `display: none`, so the keyboard still reaches them,
 * and click-through while hidden.
 */
export const sidebarHoverAction = cn(
	"flex w-0 shrink-0 items-center justify-end gap-px overflow-hidden",
	"pointer-events-none opacity-0 transition-opacity duration-fast ease-out",
	"group-hover/row:pointer-events-auto group-hover/row:w-auto group-hover/row:opacity-100",
	"group-focus-visible/row:pointer-events-auto group-focus-visible/row:w-auto group-focus-visible/row:opacity-100",
	"has-focus-visible:pointer-events-auto has-focus-visible:w-auto has-focus-visible:opacity-100",
	"[&:has([data-state=open])]:pointer-events-auto [&:has([data-state=open])]:w-auto [&:has([data-state=open])]:opacity-100",
);

/**
 * The hover action's button, on a kit `IconButton ghost xs` with the inset
 * ring: the fold chevron's size, so a row's controls read as one set.
 */
export const sidebarRowAction = sidebarControlWash;

/* ============================== Tree ===================================== */

/**
 * What an open page with no pages inside shows under itself: the kit's
 * `EmptyState`, one row tall, at the child's indent. Pair with
 * `sidebarIndent(depth + 1)`.
 */
export const sidebarNoPages = "h-7 items-start py-0";

/* ============================== Loading ================================== */

/** Row-shaped placeholder, so the sidebar does not move when the tree lands. */
export const sidebarSkeletonRow = "flex h-7 items-center pr-1.5";

/** The bar inside a skeleton row, on a kit `Skeleton`. */
export const sidebarSkeletonBar = "h-3 w-full rounded-sm";
