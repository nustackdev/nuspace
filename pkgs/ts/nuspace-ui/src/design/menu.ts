// The menu of Recipes: `/` over a page and the Add page window. One anatomy,
// two containers: the groups on top, the list on the left, what the lit one is
// on the right, the keys along the bottom. Only the container's size and
// surface differ. The Move to page window wears its rows and its keys.
//
// Every length is a softstone step. The left edge is one line: the glass, the
// icons, the titles and the keys all start 12 in.
//
// Plus the width of a Cell's menu.

import { cn, menuItemVariants, toggleVariants } from "@softstone/ui";

/**
 * A Cell's menu, off a tree row, its header or its window in the tray: one
 * width for all, wide enough that a label and its shortcut caps never crowd each other.
 */
export const cellMenu = "w-64";

/* ================================= Sizes ================================= */

/** A row's height, in px. */
export const MENU_ROW = 24;

/** The other fixed heights, which `menuHeight` adds up. */
const HEIGHT = { field: 45, groups: 37, foot: 33, title: 28, pad: 4, line: 2 };

/** How short and how tall the panel may get: the right side needs some room. */
const WINDOW = { min: 320, max: 540 };
const INLINE = { min: 280, max: 392 };

/**
 * The panel's height, from the whole list before anything is typed: a short
 * list gets a short panel, and nothing moves while the list narrows.
 */
export function menuHeight(
	where: "window" | "inline",
	{ rows, titles, groups }: { rows: number; titles: number; groups: boolean },
): number {
	const { min, max } = where === "window" ? WINDOW : INLINE;
	const list = rows * MENU_ROW + titles * HEIGHT.title + (titles ? 1 : 2) * HEIGHT.pad;
	const field = where === "window" ? HEIGHT.field : 0;
	const frame = field + (groups ? HEIGHT.groups : 0) + HEIGHT.foot + HEIGHT.line;
	return Math.min(max, Math.max(min, list + frame));
}

/** Gap to the line, and the room kept to the window's edges. */
export const MENU_GAP = 4;
export const MENU_EDGE = 8;

/**
 * How large it opens on a line. As wide as the text column (`--doc-measure`):
 * with less room it narrows to 480, and only then moves off the line's start.
 * As tall as it wants to be under the line, or with less, down to 280. Under
 * that it goes above, when the room there is larger.
 */
export function menuInlineBox(line: DOMRect, wanted: number): { width: number; height: number } {
	const right = window.innerWidth - line.left - MENU_EDGE;
	const below = window.innerHeight - line.bottom - MENU_GAP - MENU_EDGE;
	const above = line.top - MENU_GAP - MENU_EDGE;
	const room = below >= Math.min(wanted, INLINE.min) ? below : Math.max(below, above);
	const width = Math.max(480, Math.min(592, right));
	return {
		width: Math.min(width, window.innerWidth - 2 * MENU_EDGE),
		height: Math.min(wanted, room),
	};
}

/* ============================= The containers ============================ */

/** The window, on a softstone `DialogContent`: its top where a full one is centered, whatever its height. */
export const menuWindow = cn(
	"top-[max(0.5rem,calc(50dvh-17rem))] flex max-h-[calc(100dvh-1rem)] max-w-[min(45rem,calc(100vw-1rem))]",
	"translate-y-0 flex-col gap-0 overflow-hidden p-0",
	"data-[state=open]:duration-base data-[state=closed]:duration-base",
);

/** Inline, on a softstone `PopoverContent`: its surface and motion as they are. */
export const menuInline = "flex flex-col overflow-hidden p-0";

/** The window's field, as softstone's palette has it. Inline, the line on the page is the field. */
export const menuField = cn(
	"flex h-11 shrink-0 items-center gap-2 border-b border-border-subtle px-3",
	"[&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:text-text-secondary",
);

export const menuInput = cn(
	"h-full min-w-0 flex-1 bg-transparent text-xl text-text-primary outline-hidden",
	"placeholder:text-text-muted",
);

/* =============================== The groups ============================== */

export const menuGroupsBar = "relative shrink-0 border-b border-border-subtle";

/** One line, whatever their number: it scrolls sideways and fades where there is more. */
export function menuGroupsLine(more: { left: boolean; right: boolean }): string {
	return cn(
		"flex h-9 items-center gap-0.5 overflow-x-auto px-1.5 scrollbar-none",
		more.left &&
			more.right &&
			"[mask-image:linear-gradient(to_right,transparent,black_2rem,black_calc(100%-2rem),transparent)]",
		more.left && !more.right && "[mask-image:linear-gradient(to_right,transparent,black_2rem)]",
		more.right && !more.left && "[mask-image:linear-gradient(to_left,transparent,black_2rem)]",
	);
}

/** One group, softstone's small toggle. With nothing in it for what is typed it steps back. */
export function menuGroup(any: boolean): string {
	return cn(toggleVariants({ size: "sm" }), "max-w-40 shrink-0", !any && "opacity-50");
}

/* ================================ The list =============================== */

/** All under the field. Under 480 wide (`form`) it has only the list. */
export const menuPanel = "@container flex min-h-0 flex-1 flex-col";
export const menuSides = "flex min-h-0 flex-1";
/** In place of both sides, when there is nothing to list. */
export const menuNoRows = "flex min-h-0 flex-1 items-center justify-center";

/** The list: two fifths, 272 at most. All of it when alone. */
export const menuListSide = "min-h-0 w-2/5 max-w-68 shrink-0 @max-form:w-full @max-form:max-w-none";

/** Its rows. Without a title over the first one it has its own air on top. */
export function menuRows(titled: boolean): string {
	return cn("px-1 pb-1", !titled && "pt-1");
}

/** A package, or that the matches are outside the group. It stays while its rows pass under it. */
export const menuTitle = cn(
	"sticky top-0 z-10 flex h-7 select-none items-end bg-bg-elevated px-2 pb-1",
	"text-xs font-medium text-text-muted",
);

/**
 * A row, 24 tall: softstone's menu row on one line. Lit by `data-selected`, with
 * no fade, as it has to keep up with the keys. A finger gets softstone's 44.
 */
export const menuRow = cn(
	menuItemVariants({ size: "list" }),
	"h-6 w-full scroll-mt-7 scroll-mb-1 py-0 text-left leading-none transition-none [&_svg]:size-3.5",
	"in-data-softstone-touch:h-11",
);
export const menuRowTitle = "min-w-0 truncate leading-5";
/** What the title doesn't say. It gives way first. */
export const menuRowAside = cn(
	"ml-auto min-w-0 shrink-[9] truncate pl-2 text-xs leading-5 text-text-muted",
	"in-data-[selected=true]:text-text-secondary",
);
/** The part that the query matched. */
export const menuHit = "bg-transparent font-semibold text-accent-text";

/* ============================= The right side ============================ */

export const menuDetailsSide =
	"min-h-0 min-w-0 flex-1 border-l border-border-subtle @max-form:hidden";
export const menuDetailsBody = "flex flex-col gap-4 p-4";
export const menuDetailsHead = "flex items-start gap-3";
/** Its icon in a 32 tile. */
export const menuDetailsTile = cn(
	"mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md",
	"border border-border-subtle bg-bg-surface text-text-secondary",
);
export const menuDetailsTitle = "text-lg font-semibold leading-5 text-text-primary break-words";
export const menuDetailsId = "font-mono text-xs leading-4 text-text-muted break-all";
export const menuDetailsAbout = "text-base text-text-primary break-words";
export const menuDetailsDocs = "flex flex-col gap-2 text-base text-text-secondary break-words";
export const menuDetailsCode = "rounded-sm bg-bg-sunken px-1 py-px font-mono text-sm break-words";
export const menuDetailsLabel = "mb-1 text-xs font-medium text-text-muted";
/** The arguments: names in one column, then type and default. */
export const menuArgs = cn(
	"grid grid-cols-[fit-content(45%)_minmax(0,1fr)] gap-x-4 font-mono text-sm leading-5",
);
export const menuArgName = "text-text-primary break-words";
export const menuArgType = "text-text-muted break-words";
export const menuArgDefault = "text-text-secondary";
export const menuNone = "text-base text-text-muted";
/** Its group, on a softstone `Badge`: a wash and no line, as a line barely shows on a dark menu. */
export const menuDetailsGroup = "max-w-full border-transparent bg-bg-hover";

/* =============================== The bottom ============================== */

/** The keys. In a panel with the list alone, what the lit one is about takes their place. */
export const menuFoot = cn(
	"flex h-8 shrink-0 items-center gap-4 overflow-hidden whitespace-nowrap px-3 @max-form:hidden",
	"border-t border-border-subtle bg-bg-surface text-xs text-text-muted",
);
export const menuKey = "flex items-center gap-1.5";
export const menuFootAbout = cn(
	"hidden shrink-0 border-t border-border-subtle bg-bg-surface px-3 py-2 @max-form:block",
	"text-sm text-text-secondary",
);
