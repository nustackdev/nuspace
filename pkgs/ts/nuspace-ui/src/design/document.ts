// Document-surface class recipes.
//
// The editor shell is written from zero (task-139 part 2), but its *styling*
// is not. These are the recipes every cell, gutter, handle and menu reaches
// for, so the shell never picks a token at the call site and we do not end up
// with forty one-off className strings that have to be unwound later.
//
// Everything below resolves to kit L2/L4 semantic names or the doc-* /
// cell-* names declared in ./tokens.css. No raw hex, no arbitrary values
// off the 4px grid.
//
// Density note. A document is not a panel. Horizontally it uses kit density
// (a cell's inner chrome is chrome: 32px rows, 6px radii). Vertically it is
// looser, but the air comes from the 14px/1.45 prose line box, not from
// padding: a cell is a near-plain box. See tokens.css for the full rule.

import { cn, commandSurfaceClasses, splitHandleClasses } from "@nustackdev/ui-kit";

/* ============================== Plane + column ============================ */

/**
 * Outer scroll surface, on the pane: the plane IS the background.
 * The scrollbar's lane is always reserved, so the column doesn't jump sideways
 * when the plane grows past the window and the bar appears.
 */
const docPlane = cn(
	"relative h-full w-full overflow-y-auto overflow-x-hidden [scrollbar-gutter:stable]",
	"bg-nuspace-pane text-text-primary font-display",
);

/**
 * A plane's width setting: how wide its grid runs in its pane, at most. It
 * is a cap, never more than the pane: `doc` is the reading measure,
 * `board` a dashboard's, `full` the whole pane. The server keeps the same
 * three (`nuspace.web.shapes.WIDTHS`), spelled the same on the wire.
 */
export const PLANE_WIDTHS = ["doc", "board", "full"] as const;
export type PlaneWidth = (typeof PLANE_WIDTHS)[number];

const PLANE_CAP: Record<PlaneWidth, string> = {
	doc: "[--plane-cap:var(--doc-grid-width)]",
	board: "[--plane-cap:var(--plane-board)]",
	full: "[--plane-cap:100%]",
};

/**
 * The plane's width: its grid at its widest (`PlaneWidth`), centred in the
 * pane. The column of cells takes it, and so does the inspector's column,
 * so a plane reads the same edges whichever viewer draws it. The gutters
 * keep their width at every one; the content track takes the rest.
 *
 * Beside the tray's side panel (`--plane-inset`, its reach from the pane's
 * right, set by ./pane.ts `paneBodyInset`; 0 elsewhere) the plane moves only
 * as much as the panel needs: left alone when it is clear of it, else slid
 * left, then, against the pane's left edge, narrowed down to a floor
 * (`--plane-floor`, 480); below that the panel covers its right part. All
 * in CSS off the live inset, so it follows a drag of the panel's edge with
 * no jumps. With no inset this is the plain centred column.
 *
 *   n  natural width  min(cap, pane)
 *   a  room left      pane - inset
 *   w  width          max(min(n, a), min(n, floor))
 *   l  left           max(0, min((pane - n) / 2, a - w))
 */
export function docPlaneWidth(width: PlaneWidth): string {
	return cn(
		PLANE_CAP[width],
		"[--plane-n:min(var(--plane-cap),100%)]",
		"[--plane-a:calc(100%_-_var(--plane-inset,0px))]",
		"[--plane-w:max(min(var(--plane-n),var(--plane-a)),min(var(--plane-n),var(--plane-floor)))]",
		"w-(--plane-w) max-w-full",
		"ml-[max(0px,min(calc((100%_-_var(--plane-n))_/_2),calc(var(--plane-a)_-_var(--plane-w))))]",
	);
}

/**
 * One row of a plane: the three tracks every row shares, left gutter,
 * content, right gutter (`--doc-grid`, tokens.css). Across, a row is
 * a + b + a + c + a + b + a: 4 of air, a 24px control slot, 4 of air, the
 * content, and the same again on the right, nothing else. Each cell, a
 * ghost and the drop line are each one of these, so the same
 * edges run through all of them without a row knowing about the others.
 */
export const docRow = "grid w-full grid-cols-(--doc-grid)";

/**
 * Where a row's parts go. Pinned to the first grid row as well as to their
 * column, so the order they render in never pushes one onto a second line.
 */
export const docGutterTrack = "col-[gutter-l] row-start-1";
export const docContentTrack = "col-[content] row-start-1 min-w-0";

/**
 * The column of cells. Each child is a `docRow`, and the ones that are not
 * (the tail, the slash menu) span it or sit over it.
 *
 * No pad of its own: above the first cell the pane's top frame is the air
 * (`paneBody`), the plane's name being the header's. Under the last cell
 * the tail is the air.
 */
export function docColumn(width: PlaneWidth = "doc"): string {
	return cn("relative", docPlaneWidth(width), "flex flex-col gap-doc-cell-gap");
}

/**
 * The scroll surface as the flex child a pane mounts it as.
 *
 * No side pad: the gutters' outer 4 of air is what keeps a cell's controls
 * off the divider of a split, the same as in a pane body (`paneBody`). The
 * grid keeps everything else inside: its gutters are tracks, not overhangs,
 * so nothing hangs past the pane's edge at any width.
 */
export const docPlaneSurface = cn(docPlane, "flex min-w-0 flex-1 flex-col");

/**
 * A pane with no plane to draw: there is none by that id, or it runs without
 * a view. The kit's `EmptyState` in the document grid's content track,
 * centred in the pane's height, with its one way out under it.
 */
export const docPlaneAbsent = cn(docRow, docPlaneWidth("doc"), "flex-1 content-center");

/**
 * A ghost input: the line where a cell will be, before there is one.
 *
 * It says nothing at rest. A permanent control sitting at the foot of every
 * document repeating its own instructions is the loudest thing on a plane
 * whose job is to be quiet, and the affordance costs nothing to defer -- the
 * hint arrives the instant the caret does, which is the only moment it is an
 * answer to anything. Hence the transparent placeholder rather than a
 * conditional label: the text is always there for a screen reader, it is
 * merely not ink until you are in it.
 *
 * It sits in a `docRow`'s content track, where a cell's box sits, and its
 * line is a text cell's first line: same inset, same type. No side pad, like
 * a cell: the text starts on the content track's edge.
 */
export const docGhost = (hinted: boolean) =>
	cn(
		docContentTrack,
		"w-full rounded-sm border-0 bg-transparent outline-none",
		"py-doc-line",
		"text-lg text-text-primary",
		// An empty plane shows its hint at rest; otherwise only with the caret in.
		hinted
			? "placeholder:text-text-muted"
			: "placeholder:text-transparent focus:placeholder:text-text-muted",
	);

/**
 * The run-off under the last cell, and the click target that opens it.
 *
 * Two jobs, one box. A document wants air past its end -- ending flush with
 * the window bottom reads as truncation -- and that air is also the only
 * large, obvious place to click to start writing, which is what every
 * document surface people already use does. `cursor-text` is the promise;
 * `docGhost` below the last cell is what the click lands in. A plane that
 * cannot be written on has no ghost to land in, so it makes no promise:
 * the plain arrow.
 */
export function docTail(editable: boolean): string {
	return editable ? "h-doc-tail w-full shrink-0 cursor-text" : "h-doc-tail w-full shrink-0";
}

/** Code inside a cell. Editor tier is 14px mono, per typography.md §1. */
export const docCode = "font-mono text-lg text-text-primary";

/* ============================== Cell ==================================== */

export interface CellStateFlags {
	/** The caret lives in this cell. No fill: the caret marks it. */
	focused?: boolean;
	/** Whole-cell selection, one cell or many. The same fill as a hover. */
	selected?: boolean;
	/** This cell is the one being dragged. Ghosted while it travels. */
	dragging?: boolean;
}

/**
 * A cell's row: its grip in the left gutter, its box (`docCell`) in the
 * content track, and its + in the right gutter (`docGutterLane`). Never
 * shorter than its controls (`--spacing-doc-row`), so they always fit
 * inside it and never reach into the next row. A dragged cell fades whole, controls and all, while it
 * travels.
 *
 * `data-selected` marks the one selected cell, which shows its controls.
 */
export function docCellRow(state: CellStateFlags = {}): string {
	return cn(docRow, "group/cell relative min-h-doc-row", state.dragging && "opacity-40");
}

/**
 * One cell's box, in its row's content track. The content flows normally at
 * full measure; the gutter is its own track beside it, so nothing the gutter
 * renders can shift the reading column.
 *
 * Near-plain: the same small pad top and bottom for every cell, whatever it
 * mounts, and none at the sides: there the gutters' inner 4 of air is the
 * air, so the text runs the whole content track. What it holds brings its
 * own air (prose pads its own box, a widget has its chrome), so the cell
 * adds only enough that its content never touches the next cell.
 *
 * A cell has one fill, neutral (doc-hover), for every state it tints in:
 * the grip hovered, the cell selected, alone or with others. On a document
 * a quiet single tint reads better than a ladder of them.
 *
 * The cell does NOT tint on its own hover. Reading is the primary act on
 * this surface and the pointer crosses every cell on the way to anywhere,
 * so a fill that follows the cursor down the plane is noise against the one
 * thing the reader is trying to do. The tint is scoped to the drag handle
 * instead: it fires when the pointer is on the affordance that acts on the
 * whole cell, which is the only moment "this cell" is the unit you mean.
 * `:has()` rather than a React hover flag, because tracking pointer-enter
 * per cell would rerender the document on every mouse move.
 */
export function docCell(state: CellStateFlags = {}): string {
	return cn(
		docContentTrack,
		"relative rounded-sm",
		"py-doc-cell",
		"transition-colors duration-fast ease-out",
		// The grip is in the gutter, a sibling of this box, so its hover is
		// read off the row.
		"group-has-[[data-cell-grip]:hover]/cell:bg-doc-hover",
		state.selected && "bg-doc-hover",
		// The caret's cell gets no fill: it is already marked by the caret.
	);
}

/**
 * A gutter of a cell's row: a + b + a, its one control centred in the 20px
 * slot. Left, the grip; right, the add. A document at rest shows text, not
 * controls, so both show only when this row is the one in question:
 * hovered, a control reached by keyboard, it is the one selected cell, or
 * its menu is open. All of it is read off the row in CSS, so no row knows
 * about any other and the plane does not arbitrate.
 *
 * The top pad (`--spacing-doc-gutter-top`) puts the 24px control on a text
 * cell's first line. The slot stays whether the control shows or not.
 */
export function docGutterLane(side: "left" | "right"): string {
	return cn(
		side === "left" ? "col-[gutter-l]" : "col-[gutter-r]",
		"row-start-1 flex justify-center items-start px-doc-air pt-doc-gutter-top",
		"select-none opacity-0 transition-opacity duration-fast ease-out",
		"group-hover/cell:opacity-100",
		"group-has-[[data-cell-gutter]_:focus-visible]/cell:opacity-100",
		"group-data-[selected]/cell:opacity-100",
		"group-has-[[data-cell-grip][data-menu=open]]/cell:opacity-100",
	);
}

/**
 * The control in a lane. Sticky: in a tall cell it rides the top of the
 * viewport while the cell is on screen, the lane as its track.
 */
export const docGutterControls = "sticky top-2 flex";

/**
 * Extra classes for the grip on top of a kit `IconButton ghost sm`. Only the
 * grab cursor is ours; the box, the glyph, the hover and the focus ring are
 * the kit's, the same as the + on the other side. At 24 the box is its own
 * hit target, WCAG 2.2's minimum.
 */
export const docDragHandle = "cursor-grab active:cursor-grabbing";

/**
 * Drop indicator drawn between two cells during a drag. 2px accent line,
 * across the content track: it rides the top of the cell it would land
 * above, or a zero-height row after the last one.
 */
export const docDropIndicator = cn(
	"pointer-events-none absolute inset-x-0 h-doc-rail -translate-y-1/2",
	"rounded-full bg-doc-drop-line",
);

/** The drop line under a cell: the last of a strip's column, dropped under. */
export const docDropBelow = cn(docDropIndicator, "top-full");

/**
 * The drop line down one side of a cell's box: a drop there puts the cell
 * beside it, making a strip or a new column (../plane/layout/drag.ts).
 * The same 2px accent line as between cells, stood upright.
 */
export function docDropSide(side: "left" | "right"): string {
	return cn(
		"pointer-events-none absolute inset-y-0 z-10 w-doc-rail -translate-x-1/2",
		"rounded-full bg-doc-drop-line",
		side === "left" ? "left-0" : "left-full",
	);
}

/** What a side drop says (a kit `Badge`), in the cell's top corner on that side. */
export function docDropSideHint(side: "left" | "right"): string {
	return cn("pointer-events-none absolute top-1 z-10", side === "left" ? "left-2" : "right-2");
}

/* ============================== Layout ==================================== */
//
// A web plane draws its cells from its layout (../plane/layout/model.ts):
// a cell alone is an ordinary row; a strip is one item of the column whose
// columns sit side by side at their shares, each a stack of ordinary rows.
// Every cell keeps its own three tracks, so a strip's cells keep their
// gutters and controls; the strip spans the whole row, gutters included.

/** A strip: one item of the plane's column. */
export const docStrip = "relative w-full";

/** The kit's resizable group a strip's columns sit in: as tall as its tallest column. */
export const docStripGroup = "h-auto items-stretch overflow-visible";

/** One column of a strip: its cells stacked, with the column's gap. */
export const docStripColumn = "flex min-w-0 flex-col gap-doc-cell-gap overflow-visible";

/**
 * The kit's resize handle between two columns. No hairline at rest: the
 * gutters already part the columns; the kit's accent line shows on hover
 * and while it drags.
 */
export const docStripHandle = "bg-transparent";

/** The drop line above a strip, across its content (between the outer gutters). */
export const docStripDrop = cn(
	"pointer-events-none absolute top-0 left-(--doc-gutter) right-(--doc-gutter) h-doc-rail",
	"-translate-y-1/2 rounded-full bg-doc-drop-line",
);

/**
 * The box a press off the cells drags out to select them. The selection's
 * Afterglow wash and line, sharp, over everything in the pane and in the way of
 * nothing. Placed in viewport coordinates by the plane.
 */
export const docBoxSelect = cn(
	"pointer-events-none fixed z-40 border border-doc-box-line bg-doc-box",
);

/* ============================== Areas ===================================== */
//
// A plane's layout has five areas (../plane/layout/model.ts), each a list of
// rows drawn like the body's: top and bottom stuck to the pane's top and
// bottom while body scrolls between, left and right rails beside body, a
// column of cells each with its own scroll. An empty area takes no space.
//
// It all rides the pane body's one scroller (./pane.ts `paneBodyScroll`, a
// size container, so `100cqh` is the height it shows). Top and bottom are
// sticky, and reach into the body's frame (`--spacing-doc-pad-y`) so they
// keep that air stuck as they had it at rest. A rail is sticky under top,
// as tall as what top and bottom leave: the plane sets their heights on
// itself (`--area-top-h`, `--area-bottom-h`), the frame's air when absent.

/** The plane's root once it lays out areas: the whole width of the pane, filling its height. */
export const docAreas = "relative flex w-full min-w-0 flex-1 flex-col outline-none";

/** What a stuck area paints on: the pane's own fill, over the body passing under. */
const docAreaStuck = "sticky z-[15] bg-nuspace-pane";

/** Top: stuck to the pane's top, the frame's air above its rows, a hairline under them. */
export const docAreaTop = cn(
	docAreaStuck,
	"top-0 -mt-doc-pad-y border-b border-border-subtle pt-doc-pad-y pb-doc-line",
);

/** Bottom: stuck to the pane's bottom, clear of the tray's bottom panes, a hairline over its rows. */
export const docAreaBottom = cn(
	docAreaStuck,
	"bottom-0 border-t border-border-subtle pt-doc-line",
	"-mb-[calc(var(--spacing-doc-pad-y)_+_var(--tray-bottom,0px))]",
	"pb-[calc(var(--spacing-doc-pad-y)_+_var(--tray-bottom,0px))]",
);

/** Between top and bottom: the rails and the body side by side, rails at the pane's edges. */
export const docAreaMiddle = "flex min-w-0 flex-1 items-start";

/** The body: the scrolling middle, its column centred in what the rails leave. */
export function docAreaBody(underTop: boolean): string {
	return cn("flex min-w-0 flex-1 flex-col self-stretch", underTop && "pt-doc-line");
}

/**
 * A rail: sticky under top, as tall as the pane shows between top and
 * bottom, at its width (set inline). Its cells scroll in it. The hairline on
 * its body side is its resize handle (`docRailHandle`). However wide it was
 * made, it gives way to the body: never more than half of what leaves the
 * body 20rem, never under 8rem.
 */
export const docRail = cn(
	"group/rail sticky top-(--area-top-h) z-[5] flex shrink-0 flex-col",
	"max-w-[max(8rem,calc((100cqw_-_20rem)_/_2))]",
	"h-[calc(100cqh_-_var(--area-top-h)_-_var(--area-bottom-h))]",
);

/** A rail's resize handle, on its body side: the kit's split hairline. */
export function docRailHandle(side: "left" | "right"): string {
	return cn(
		splitHandleClasses("horizontal"),
		"absolute inset-y-0",
		side === "left" ? "right-0" : "left-0",
	);
}

/**
 * A rail's head: its fold button at the pane's edge, quiet until the rail is
 * hovered or the button has the keyboard, like a pane header's actions.
 */
export function docRailHead(side: "left" | "right"): string {
	return cn(
		"flex h-7 shrink-0 items-center px-1",
		side === "left" ? "justify-start" : "justify-end",
		"opacity-0 transition-opacity duration-fast ease-out",
		"group-hover/rail:opacity-100 focus-within:opacity-100",
	);
}

/** A rail's cells, in its own scroll: a column like the body's, the whole rail wide. */
export const docRailScroll = "min-h-0 flex-1";
export const docRailColumn = "flex flex-col gap-doc-cell-gap pb-doc-pad-y";

/**
 * A rail folded to the pane's edge: a narrow strip holding the button that
 * unfolds it, the hairline on its body side.
 */
export function docRailFolded(side: "left" | "right"): string {
	return cn(
		"sticky top-(--area-top-h) flex w-8 shrink-0 flex-col items-center",
		"h-[calc(100cqh_-_var(--area-top-h)_-_var(--area-bottom-h))]",
		side === "left" ? "border-r" : "border-l",
		"border-border-subtle",
	);
}

/**
 * The drop zones at the pane's edges, one per area that has no rows to aim
 * at (empty, or a folded rail), shown only while a cell is dragged. A thin
 * band at rest, the size of a hit; aimed, the drop region every drop target
 * draws (./shell.ts `deskDropRegion`) with what it does on a Badge.
 */
export const docZones = "pointer-events-none absolute inset-0 z-30";

const ZONE_BAND: Record<"top" | "left" | "right" | "bottom", string> = {
	top: "inset-x-0 top-0 h-10",
	bottom: "inset-x-0 bottom-0 h-10",
	left: "inset-y-0 left-0 w-10",
	right: "inset-y-0 right-0 w-10",
};

/** One zone's hit band, on its edge. */
export function docZone(area: "top" | "left" | "right" | "bottom"): string {
	return cn("pointer-events-auto absolute flex items-center justify-center", ZONE_BAND[area]);
}

/** A zone at rest: a dashed edge line on the pane side, saying a drop can land here. */
export function docZoneIdle(area: "top" | "left" | "right" | "bottom"): string {
	const line: Record<typeof area, string> = {
		top: "inset-x-2 top-1 h-0 border-t-2",
		bottom: "inset-x-2 bottom-1 h-0 border-b-2",
		left: "inset-y-2 left-1 w-0 border-l-2",
		right: "inset-y-2 right-1 w-0 border-r-2",
	};
	return cn("absolute rounded-full border-dashed border-doc-drop-line/50", line[area]);
}

/** A zone aimed at: the drop wash and line over its band, its Badge centred. */
export const docZoneAimed = cn(
	"absolute inset-0 flex items-center justify-center",
	"bg-doc-drop ring-[1.5px] ring-doc-drop-line ring-inset",
);

/* ============================== Cell interior =========================== */
//
// Every cell is a live program, so its interior is kit density even though the
// plane around it is not: the type inside it is chrome type, and the code box
// gets the same bordered-and-sunken treatment an editor in a tool gets. What makes it a document cell and not a
// panel is the outside - the gutter, the measure, the cell padding - and that
// is `docCellRow` and `docCell`'s job.
//
// The cell has no control row of its own. Its status, id, key and source
// live in its menu, off the grip in the gutter, so what is left inside the
// cell is only what the program produced.

/** The cell's own stack: alert, editor, fields. All output, no chrome. */
export const docProgram = "flex flex-col gap-1";

/**
 * The open source editor's foot: what saving does, and where the buffer
 * stands. One line under the editor for as long as it is open, whatever it
 * says, so a change of state never moves the cells below.
 *
 * Quiet and left-aligned, where the eye already is: under the code's start.
 */
export const docSourceFoot = "flex h-5 items-center gap-1.5 text-xs text-text-muted";

/** The dot in front of "unsaved". */
export const docSourceDot = "size-1.5 rounded-full bg-current";

/**
 * The cell's mounted ui: a plain block around the cell's own root node, a
 * Column the server roots every cell's refs under (`cell_ui`). That Column
 * spaces the refs; this adds no flow and no gap of its own.
 */
export const docProgramFields = "block min-w-0";

/**
 * The line a cell that mounts nothing keeps, one line high: a kit `Badge
 * dashed`, set in mono like the lens's empty value (ui-kit's lens columns).
 * `leading-none` again because the badge's own is merged away by its size.
 */
export const docProgramHeadless = "flex py-1";
export const docProgramHeadlessChip = "select-none font-mono font-normal leading-none";

/**
 * A cell whose view is on the way: two kit `Skeleton` text lines, the second
 * shorter, like the rail's. Small, so a waiting cell never pushes the page.
 */
export const docProgramLoading = "flex flex-col gap-1.5 py-1";
export const docProgramLoadingLine = "w-2/3";
export const docProgramLoadingLineShort = "w-1/3";

/* ============================== Viewer skeleton =========================== */

// What a pane shows while its plane is on the way, at boot and on a switch
// alike: a few cells, as kit `Skeleton` bars on the same grid the real plane
// uses, so nothing moves sideways when it lands.

/** The whole placeholder, filling the pane's scroll surface. */
export const docSkeleton = "flex min-w-0 flex-1 flex-col";

/** One cell's worth: text lines in the content track, at the cell's pad. */
export const docSkeletonCell = cn(docContentTrack, "flex flex-col gap-2 py-doc-cell");

/* ============================== Status ================================== */

/**
 * The traceback / diagnostic body inside a cell's status panel. The panel
 * itself is the kit's `Alert` (it already owns the wash, the line, the tone
 * icon and `role="alert"`); all that is left for the document layer is the
 * fact that a python traceback is preformatted text and has to be able to
 * scroll sideways without widening the reading column.
 */
export const docStatusTrace = cn(
	"font-mono text-sm whitespace-pre-wrap break-words",
	"max-h-64 overflow-auto",
);

/* ============================== Slash menu =============================== */

/**
 * The slash menu: a command box, not a dropdown. A kit popover wearing the
 * command palette's surface, rows and headings, since focus stays in the
 * ghost and the palette would take it. Its height is the room it opened
 * into, up to a cap.
 */
export const docSlashMenu = cn(
	commandSurfaceClasses,
	"flex w-[26rem] max-w-[calc(100vw-2rem)] flex-col p-0",
	"max-h-[min(27.5rem,var(--radix-popover-content-available-height))]",
);

/** The scrolling rows, between the edge and the footer. */
export const docSlashList = "min-h-0 flex-1 overflow-y-auto overflow-x-hidden p-1.5";
