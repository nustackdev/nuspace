// The BlockFrame's own class recipes (../page/BlockFrame.tsx): what the
// frame adds around a block's row and body (../design/document.ts holds the
// row, the block box and the program's parts).

/**
 * A frame that has drawn nothing yet holds 50px; the hold goes once anything
 * draws and the block takes its content's height. Undrawn: its program with
 * nothing in it, its view's skeleton, or an empty view. An open source or
 * "No view" is drawn. Without
 * it a batch of undrawn blocks is a few px each, so hundreds mount at once.
 * Only direct parts are read, so a frame drawn inside a block's view never
 * holds the outer one. On the bare frame and the full frame's body.
 */
export const blockFrameUndrawn =
	"[&:has(>[data-block-program]:empty,>[data-block-program]>[data-view-loading],>[data-block-program]>[data-block-ui]:empty)]:min-h-[50px]";

/** A bare frame: the body alone, at the page's full content width. */
export const blockFrameBare = "relative min-w-0";
