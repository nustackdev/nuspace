// Mobile shell class recipes (../mobile).
//
// The phone's frame: one screen at a time, the visible height (`dvh`, not the
// screen behind the browser bars), nothing under the notch or the home
// indicator. Same ground and the same kit roles as desktop; only the frame
// differs. See go/projects/nustackdev/design/language/mobile.md.

import { cn, controlSize } from "@nustackdev/ui-kit";

/**
 * The window, the kit AppFrame (visible height, safe areas, the dock under
 * the screen) on the page's ground.
 */
export const mobileRoot = "bg-nuspace-pane";

/** The plane on the screen: full width, its own scroller. */
export const mobileScreen = "relative flex min-h-0 min-w-0 flex-1";

/** A whole-screen note (pending, missing, booting). */
export const mobileMissing = "min-h-0 flex-1";

/**
 * The disconnect banner: a small pill over the top of the screen,
 * clear of the notch, there only while the connection is down. It takes no
 * taps, so whatever is under it still works.
 */
export const mobileBanner = cn(
	"pointer-events-none absolute inset-x-0 z-40 flex justify-center",
	"top-[calc(env(safe-area-inset-top)+8px)]",
);

/* ============================== The dock ================================== */

/*
 * The phone's places (../mobile/dock/Dock.tsx): the kit BottomBar, its bar,
 * items and lit state the kit's, in the frame's flow under the screen. It
 * stands over the sidebar screen, which stops at its top edge. Hidden while
 * cells are edited: the screen takes its room.
 */

/** The dock on the page's ground. */
export const mobileDock = "bg-nuspace-pane";

/**
 * The room a scrolled list leaves at its end, so the last row does not sit
 * on the dock's edge. Padded on the content, not on the scroller: a
 * scroller's own end padding is dropped by some engines (WebKit, a flex
 * scroller), the content's never is.
 */
export const mobileScrollEnd = "pb-6";

/* ============================== The sidebar screen ======================== */

/**
 * The sidebar screen's column inside the kit's screen Sheet, which places it
 * between the frame's edges, slides it and takes the sideways drag: its
 * AppBar, then the rows.
 */
export const mobileSidebarScreen = "flex min-h-0 min-w-0 flex-1 flex-col";

/**
 * The rows under the bar, scrolled. `pan-y` again here: a scroller starts
 * its own touch-action, so the panel's does not reach the rows, and the
 * browser would take the sideways drag. Its sides are the keyline
 * (`--frame-gutter`) less the row's own 12px pad, so a row's icon, and the
 * glyph in its 44px trail, sit on the keyline, in line with the AppBar's.
 */
export const mobileSidebarBody =
	"min-h-0 flex-1 touch-pan-y overflow-y-auto overscroll-contain px-[calc(var(--frame-gutter)-0.75rem)]";

/** The sections, 16px apart, the last one off the dock's edge. */
export const mobileSidebarList = cn("flex flex-col gap-4", mobileScrollEnd);

/** A section: its title, then its rows. */
export const mobileSection = "flex flex-col";

/** A section title that folds: the rows' radius and their pressed wash. */
export const mobileSectionFold = "rounded-lg active:bg-bg-press";

/*
 * The row anatomy, one for every line on the sidebar screen:
 *
 *   | pad 12 | indent 32 a level | lead 32 | label | trail 44 |
 *
 * The lead is a 20px icon and the 12px gap to the label, so a child's icon
 * sits under its parent's label. The trail is a 44px tap lane at the right
 * edge holding every chevron and every +, one column down the screen. The
 * row and the trail are the kit's lg step (`controlSize`), the touch size.
 */

/** The row's lanes, as the row's kind draws them. */
const ROW_KIND = {
	row: cn(controlSize.minHeight.lg, "rounded-lg text-base text-text-secondary"),
	note: cn(controlSize.minHeight.lg, "text-sm text-text-muted"),
	head: cn(controlSize.minHeight.lg, "text-sm font-medium text-text-muted"),
} as const;

/**
 * One row, 44px: sized for the thumb for real. The same washes as desktop's
 * rows, pressed rather than hovered. No callout or text selection on a
 * long-press. Only rows (not notes or titles) take the wash.
 */
export function mobileRow(
	kind: keyof typeof ROW_KIND,
	selected: boolean,
	className?: string,
): string {
	return cn(
		"relative flex w-full min-w-0 items-center text-left select-none",
		"[-webkit-touch-callout:none]",
		ROW_KIND[kind],
		kind === "row" &&
			(selected ? "bg-bg-press text-text-primary active:bg-bg-press-strong" : "active:bg-bg-press"),
		className,
	);
}

/** Left pad for a row at `depth`, as an inline style: 12px, then one lead (32px) a level. */
export function mobileIndent(depth: number): { paddingLeft: string } {
	return { paddingLeft: `calc(0.75rem + ${depth} * 2rem)` };
}

/**
 * The lead lane: 32px, its icon 20px at the lane's start, whatever the icon
 * is. The lane sets the size, not the call site: a lucide glyph, a plane's
 * emoji (its box and its type), a strip's composite and a skeleton all come
 * out 20px.
 */
export const mobileRowLead = cn(
	"flex w-8 shrink-0 items-center text-text-muted",
	"[&>svg]:size-5 [&>span]:size-5 [&>span]:text-[1.125rem]",
);

/**
 * A strip row's lead: its planes' icons in the 20px box every row's icon
 * takes, never bigger. Each cell is placed by ../mobile/sidebar/model.ts
 * `compositeOf` (inline left, top, width, height), on whole pixels so the
 * glyphs stay crisp at 2x and 3x.
 */
export const mobileComposite = "relative block";

/** One cell of a composite, its icon 10px: a lucide glyph or an emoji. */
export const mobileCompositeCell = cn(
	"absolute flex items-center justify-center",
	"[&>svg]:size-2.5 [&>span]:size-2.5 [&>span]:text-[9px]",
);

/** The +N in a composite's last cell: the planes past the first three. */
export const mobileCompositeMore =
	"text-[8px] leading-none font-semibold tracking-tighter text-text-secondary tabular-nums";

/**
 * A strip row's label: its planes' titles on one line, truncating, and the
 * +N of the titles the line cannot show in full after them, never cut.
 */
export const mobileStripLabel = "flex w-full min-w-0 items-baseline";
export const mobileStripTitles = "min-w-0 truncate";
export const mobileStripMore = "shrink-0 pl-1 text-text-muted tabular-nums";

/** A row's label, truncating. */
export const mobileRowLabel = "min-w-0 flex-1 truncate";

/** The lead and label as one link, inside a row with its own trail button. */
export const mobileRowMain = cn(
	"flex min-w-0 flex-1 items-center outline-hidden",
	controlSize.minHeight.lg,
);

/** The trail lane: 44px at the row's right edge, the glyph centred. */
export const mobileRowTrail = cn(
	"flex shrink-0 items-center justify-center self-stretch",
	controlSize.width.lg,
);

/** The chevron of a folding row, turned down when open: one glyph and one turn for all. */
export function mobileChevron(open: boolean): string {
	return cn(
		"size-5 shrink-0 text-text-muted transition-transform duration-fast",
		open && "rotate-90",
	);
}

/* ============================== Sheets ==================================== */

/** A package's title between a sheet's rows. */
export const mobileSheetGroup =
	"pt-4 pb-1 text-sm font-medium text-text-muted select-none first:pt-0";

/** A muted line in a sheet. */
export const mobileSheetNote = "py-3 text-sm text-text-muted";

/** A sheet's form: room for the field's focus ring inside the scroller. */
export const mobileSheetForm = "pt-1";

/** A row's label inside a sheet, truncating. */
export const mobileSheetLabel = "min-w-0 flex-1 truncate";

/** The toasts: on top, clear of the notch, the keyboard and the dock. */
export const mobileToaster = "top-[env(safe-area-inset-top)] bottom-auto max-w-none";

/* ============================== The plane screen ========================== */

/**
 * The plane's scroller: the whole screen between the header and the dock,
 * native scroll.
 */
export const mobilePlaneScroll =
	"min-h-0 min-w-0 flex-1 overflow-y-auto overflow-x-hidden overscroll-y-contain";

/**
 * The plane: no gutters, its cells one under another at the full width, the
 * last one off the dock's edge. Its sides are the keyline less a cell's own
 * pad, so a cell's content starts on the keyline, in line with the AppBar.
 */
export const mobilePlaneBody = cn(
	"flex min-w-0 flex-col gap-doc-cell-gap px-[calc(var(--frame-gutter)-var(--spacing-doc-cell))] pt-4",
	mobileScrollEnd,
);

/**
 * The plane's areas on the phone (../plane/layout/model.ts): top and bottom
 * stuck to the screen's top and bottom while body scrolls between, the
 * frame's keyline kept, a hairline from body. They reach out to the screen's
 * sides, so the hairline does, and into the body's top air and end room, so
 * they keep them stuck as they had them at rest.
 */
const mobileAreaStuck = cn(
	"sticky z-10 flex flex-col gap-doc-cell-gap bg-nuspace-pane border-border-subtle",
	"-mx-[calc(var(--frame-gutter)-var(--spacing-doc-cell))] px-[calc(var(--frame-gutter)-var(--spacing-doc-cell))]",
);

export const mobileAreaTop = cn(mobileAreaStuck, "top-0 -mt-4 border-b pt-4 pb-2");

/** Bottom: under body, pushed to the screen's bottom when body is short. */
export const mobileAreaBottom = cn(mobileAreaStuck, "bottom-0 mt-auto -mb-6 border-t pt-2 pb-6");

/** The body when the plane has a bottom: at least the screen tall, so bottom sits at its foot. */
export const mobilePlaneFill = "min-h-full";

/**
 * The tab at the screen's edge that opens a side rail's drawer: a small kit
 * button, taller than wide, flat on the edge it hangs off, raised over the
 * cells it sits on.
 */
export function mobileRailTab(side: "left" | "right"): string {
	return cn(
		"absolute top-1/2 z-20 h-12 w-5 -translate-y-1/2 bg-bg-elevated shadow-raised",
		side === "left" ? "left-0 rounded-l-none" : "right-0 rounded-r-none",
	);
}

/** A side rail's drawer: its cells under a quiet head, scrolled inside. */
export const mobileRailHead = "px-4 pt-4 pb-2 text-sm font-medium text-text-secondary";
export const mobileRailBody = cn(
	"flex min-h-0 flex-1 flex-col gap-doc-cell-gap overflow-y-auto overscroll-contain",
	// Portalled out of the frame: its keyline, or the phone's usual 16.
	"px-[calc(var(--frame-gutter,1rem)-var(--spacing-doc-cell))]",
	mobileScrollEnd,
);

/** A plane with no cells yet: a muted note pointing at the +. */
export const mobilePlaneEmpty = "px-doc-cell py-6 text-sm text-text-muted";

/**
 * One cell, the full width, its desktop pad. Browsing, it is only its
 * content: the phone's own long-press (select, copy) stays on it. Editing
 * cells, the whole cell is one tap target: a flat level line says so, no
 * callout and no selection, the document's press step under the finger. The
 * one whose sheet is open carries the same wash as a selected cell on
 * desktop (doc-hover, which a selected cell shares).
 */
export function mobileCell(pressed: boolean, editing: boolean): string {
	return cn(
		"relative min-w-0 rounded-md p-doc-cell",
		"transition-[background-color,box-shadow] duration-fast ease-out",
		editing &&
			"select-none [-webkit-touch-callout:none] ring-1 ring-border-default ring-inset active:bg-doc-active",
		pressed && "bg-doc-hover",
	);
}

/** The source screen's code: the rest of the screen under its title, scrolled inside. */
export const mobileSourceBody = "min-h-0 flex-1 overflow-y-auto overscroll-contain";

/** The source screen's title: the cell's id, set in mono. */
export const mobileSourceTitle = "truncate pr-10 font-mono text-base font-medium";

/* ============================== The desk screen =========================== */

/** The desk screen: the header, then the pages. */
export const mobileDesk = "relative flex min-h-0 min-w-0 flex-1 flex-col";

/* ============================== Tray panes ========================== */

/*
 * The phone's trays (../mobile/Tray.tsx): the kit's `TrayStack` as a
 * bottom sheet over the frame, the plane screen in each one, no header of
 * its own. While minimized the screen keeps the mini player's height clear
 * at its bottom (`TRAY_TOUCH_BAR`, set inline: it is the kit's number).
 */

/** A tray's body: the plane screen fills it, its own scroller inside. */
export const mobileTrayBody = "flex flex-col overflow-hidden";
