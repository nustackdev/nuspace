// The CellFrame's own class recipes (../cellframe/CellFrame.tsx): what the
// frame adds around a cell's row and body (../design/document.ts holds the
// row, the cell box and the program's parts).

/**
 * A frame that has drawn nothing yet holds 50px; the hold goes once anything
 * draws and the cell takes its content's height. Undrawn: its skeleton (the
 * node not landed), or its program with nothing in it, its view's skeleton,
 * or an empty view. An error, an open source or "No view" is drawn. Without
 * it a batch of undrawn cells is a few px each, so hundreds mount at once.
 * Only direct parts are read, so a frame drawn inside a cell's view never
 * holds the outer one. On the bare frame and the full frame's body.
 */
export const cellFrameUndrawn =
	"[&:has(>[data-frame-loading],>[data-cell-program]:empty,>[data-cell-program]>[data-view-loading],>[data-cell-program]>[data-cell-ui]:empty)]:min-h-[50px]";

/** A bare frame: the body alone, at the plane's full content width. */
export const cellFrameBare = "relative min-w-0";

/** The name a frame on the way holds, over its skeleton. */
export const cellFrameName = "truncate font-mono text-xs text-text-muted";
