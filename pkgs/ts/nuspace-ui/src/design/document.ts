// Document-surface class recipes.
//
// The editor shell is written from zero (task-139 part 2), but its *styling*
// is not. These are the recipes every block, gutter, handle and menu reaches
// for, so the shell never picks a token at the call site and we do not end up
// with forty one-off className strings that have to be unwound later.
//
// Everything below resolves to kit L2/L4 semantic names or the doc-* /
// block-* names declared in ./tokens.css. No raw hex, no arbitrary values
// off the 4px grid.
//
// Density note. A document is not a panel. Horizontally it uses kit density
// (a block's inner chrome is chrome: 32px rows, 6px radii). Vertically it is
// looser, but the air comes from the 14px/1.45 prose line box, not from
// padding: a block is a near-plain box. See tokens.css for the full rule.

import { cn, commandSurfaceClasses } from "@nustackdev/ui-kit";

/* ============================== Page + column ============================ */

/**
 * Outer scroll surface, on the pane: the page IS the background.
 * The scrollbar's lane is always reserved, so the column doesn't jump sideways
 * when the page grows past the window and the bar appears.
 */
const docPage = cn(
	"relative h-full w-full overflow-y-auto overflow-x-hidden [scrollbar-gutter:stable]",
	"bg-nuspace-pane text-text-primary font-display",
);

/**
 * A page's width: its grid at the reading measure, never wider than its pane,
 * centred in it. The gutters keep their width, the content track takes the
 * rest.
 */
export const docPageWidth = "mx-auto w-full max-w-doc-page";

/**
 * One row of a page: the three tracks every row shares, left gutter,
 * content, right gutter (`--doc-grid`, tokens.css). Across, a row is
 * a + b + a + c + a + b + a: 4 of air, a 24px control slot, 4 of air, the
 * content, and the same again on the right, nothing else. Each block, a
 * ghost are each one of these, so the same edges run through all of them without a row knowing about the others.
 */
export const docRow = "grid w-full grid-cols-(--doc-grid)";

export const docContentTrack = "col-[content] row-start-1 min-w-0";

/**
 * The column of blocks. Each child is a `docRow`, and the ones that are not
 * (the tail, the slash menu) span it or sit over it.
 *
 * No pad of its own: above the first block the pane's top frame is the air
 * (`paneBody`), the page's name being the header's. Under the last block
 * the tail is the air.
 */
export const docColumn = cn("relative", docPageWidth, "flex flex-col gap-doc-block-gap");

/**
 * The scroll surface as the flex child a pane mounts it as.
 *
 * No side pad: the gutters' outer 4 of air is what keeps a block's controls
 * off the divider of a split, the same as in a pane body (`paneBody`). The
 * grid keeps everything else inside: its gutters are tracks, not overhangs,
 * so nothing hangs past the pane's edge at any width.
 */
export const docPageSurface = cn(docPage, "flex min-w-0 flex-1 flex-col");

/**
 * A pane with no page to draw: there is none by that id, or it runs without
 * a view. The kit's `EmptyState` in the document grid's content track,
 * centred in the pane's height, with its one way out under it.
 */
export const docPageAbsent = cn(docRow, docPageWidth, "flex-1 content-center");

/**
 * A ghost input: the line where a block will be, before there is one.
 *
 * It says nothing at rest. A permanent control sitting at the foot of every
 * document repeating its own instructions is the loudest thing on a page
 * whose job is to be quiet, and the affordance costs nothing to defer -- the
 * hint arrives the instant the caret does, which is the only moment it is an
 * answer to anything. Hence the transparent placeholder rather than a
 * conditional label: the text is always there for a screen reader, it is
 * merely not ink until you are in it.
 *
 * It sits in a `docRow`'s content track, where a block's box sits, and its
 * line is a text block's first line: same inset, same type. No side pad, like
 * a block: the text starts on the content track's edge.
 */
export const docGhost = (hinted: boolean) =>
	cn(
		docContentTrack,
		"w-full rounded-sm border-0 bg-transparent outline-none",
		"py-doc-line",
		"text-lg text-text-primary",
		// An empty page shows its hint at rest; otherwise only with the caret in.
		hinted
			? "placeholder:text-text-muted"
			: "placeholder:text-transparent focus:placeholder:text-text-muted",
	);

/**
 * The run-off under the last block, and the click target that opens it.
 *
 * Two jobs, one box. A document wants air past its end -- ending flush with
 * the window bottom reads as truncation -- and that air is also the only
 * large, obvious place to click to start writing, which is what every
 * document surface people already use does. `cursor-text` is the promise;
 * `docGhost` below the last block is what the click lands in. A page that
 * takes no add has no ghost to land in, so it makes no promise: the plain
 * arrow.
 */
export function docTail(adds: boolean): string {
	return adds ? "h-doc-tail w-full shrink-0 cursor-text" : "h-doc-tail w-full shrink-0";
}

/* ============================== Block ==================================== */

export interface BlockStateFlags {
	/** The caret lives in this block. No fill: the caret marks it. */
	focused?: boolean;
	/** Whole-block selection, one block or many. The same fill as a hover. */
	selected?: boolean;
}

/**
 * A block's row: its grip in the left gutter, its box (`docBlock`) in the
 * content track, and its + in the right gutter (`docGutterLane`). Never
 * shorter than its controls (`--spacing-doc-row`), so they always fit
 * inside it and never reach into the next row.
 *
 * `data-selected` marks the one selected block, which shows its controls.
 */
export const docBlockRow = cn(docRow, "group/block relative min-h-doc-row");

/**
 * One block's box, in its row's content track. The content flows normally at
 * full measure; the gutter is its own track beside it, so nothing the gutter
 * renders can shift the reading column.
 *
 * Near-plain: the same small pad top and bottom for every block, whatever it
 * mounts, and none at the sides: there the gutters' inner 4 of air is the
 * air, so the text runs the whole content track. What it holds brings its
 * own air (prose pads its own box, a widget has its chrome), so the block
 * adds only enough that its content never touches the next block.
 *
 * A block has one fill, neutral (doc-hover), for every state it tints in:
 * the grip hovered, the block selected, alone or with others. On a document
 * a quiet single tint reads better than a ladder of them.
 *
 * The block does NOT tint on its own hover. Reading is the primary act on
 * this surface and the pointer crosses every block on the way to anywhere,
 * so a fill that follows the cursor down the page is noise against the one
 * thing the reader is trying to do. The tint is scoped to the grip
 * instead: it fires when the pointer is on the affordance that acts on the
 * whole block, which is the only moment "this block" is the unit you mean.
 * `:has()` rather than a React hover flag, because tracking pointer-enter
 * per block would rerender the document on every mouse move.
 */
export function docBlock(state: BlockStateFlags = {}): string {
	return cn(
		docContentTrack,
		"relative rounded-sm",
		"py-doc-block",
		"transition-colors duration-fast ease-out",
		// The grip is in the gutter, a sibling of this box, so its hover is
		// read off the row.
		"group-has-[[data-block-grip]:hover]/block:bg-doc-hover",
		state.selected && "bg-doc-hover",
		// The caret's block gets no fill: it is already marked by the caret.
	);
}

/**
 * A gutter of a block's row: a + b + a, its one control centred in the 20px
 * slot. Left, the grip; right, the add. A document at rest shows text, not
 * controls, so both show only when this row is the one in question:
 * hovered, a control reached by keyboard, it is the one selected block, or
 * its menu is open. All of it is read off the row in CSS, so no row knows
 * about any other and the page does not arbitrate.
 *
 * The top pad (`--spacing-doc-gutter-top`) puts the 24px control on a text
 * block's first line. The slot stays whether the control shows or not.
 */
export function docGutterLane(side: "left" | "right"): string {
	return cn(
		side === "left" ? "col-[gutter-l]" : "col-[gutter-r]",
		"row-start-1 flex justify-center items-start px-doc-air pt-doc-gutter-top",
		"select-none opacity-0 transition-opacity duration-fast ease-out",
		"group-hover/block:opacity-100",
		"group-has-[[data-block-gutter]_:focus-visible]/block:opacity-100",
		"group-data-[selected]/block:opacity-100",
		"group-has-[[data-block-grip][data-menu=open]]/block:opacity-100",
	);
}

/**
 * The control in a lane. Sticky: in a tall block it rides the top of the
 * viewport while the block is on screen, the lane as its track.
 */
export const docGutterControls = "sticky top-2 flex";

/**
 * The box a press off the blocks drags out to select them. The selection's
 * Afterglow wash and line, sharp, over everything in the pane and in the way of
 * nothing. Placed in viewport coordinates by the page.
 */
export const docBoxSelect = cn(
	"pointer-events-none fixed z-40 border border-doc-box-line bg-doc-box",
);

/* ============================== Block interior =========================== */
//
// Every block is a live program, so its interior is kit density even though the
// page around it is not: the type inside it is chrome type, and the code box
// gets the same bordered-and-sunken treatment an editor in a tool gets. What makes it a document block and not a
// panel is the outside - the gutter, the measure, the block padding - and that
// is `docBlockRow` and `docBlock`'s job.
//
// The block has no control row of its own. Its status, id, key and source
// live in its menu, off the grip in the gutter, so what is left inside the
// block is only what the program produced.

/** The block's own stack: alert, editor, fields. All output, no chrome. */
export const docProgram = "flex flex-col gap-1";

/**
 * What the block draws: a plain box around its refs. It adds no gap of its
 * own.
 */
export const docProgramFields = "block min-w-0";

/**
 * The line a block that mounts nothing keeps, one line high: a kit `Badge
 * dashed`, set in mono like the lens's empty value (ui-kit's lens columns).
 * `leading-none` again because the badge's own is merged away by its size.
 */
export const docProgramHeadless = "flex py-1";
export const docProgramHeadlessChip = "select-none font-mono font-normal leading-none";

/**
 * A block whose view is on the way: two kit `Skeleton` text lines, the second
 * shorter, like the rail's. Small, so a waiting block never pushes the page.
 */
export const docProgramLoading = "flex flex-col gap-1.5 py-1";
export const docProgramLoadingLine = "w-2/3";
export const docProgramLoadingLineShort = "w-1/3";

/* ============================== Viewer skeleton =========================== */

// What a pane shows while its page is on the way, at boot and on a switch
// alike: a few blocks, as kit `Skeleton` bars on the same grid the real page
// uses, so nothing moves sideways when it lands.

/** The whole placeholder, filling the pane's scroll surface. */
export const docSkeleton = "flex min-w-0 flex-1 flex-col";

/** One block's worth: text lines in the content track, at the block's pad. */
export const docSkeletonBlock = cn(docContentTrack, "flex flex-col gap-2 py-doc-block");

/* ============================== Status ================================== */

/**
 * The traceback / diagnostic body inside a block's status panel. The panel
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
