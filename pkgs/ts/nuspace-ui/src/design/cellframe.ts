// The CellFrame's own class recipes (../cellframe/CellFrame.tsx): what the
// frame adds around a cell's row and body (../design/document.ts holds the
// row, the cell box and the program's parts).

/** A bare frame: the body alone, at the plane's full content width. */
export const cellFrameBare = "relative min-w-0";

/** The name a frame on the way holds, over its skeleton. */
export const cellFrameName = "truncate font-mono text-xs text-text-muted";
