// The DOM marks a drag reads a plane by (./drag.ts), apart from the drag so
// what draws them (a CellFrame, the phone's too) never loads the drag.

/** On a plane's root: its id. Where a drag finds the plane under it. */
export const LAYOUT_PLANE = "data-layout-plane";
/** On each row the plane draws: its key, its first cell. A cell alone carries it on its own row. */
export const LAYOUT_ROW = "data-layout-row";
/** On each column of a strip: its index. */
export const LAYOUT_COLUMN = "data-layout-column";
/** On each Planes tree row: its plane id. A cell dropped on it goes to that plane's end. */
export const PLANE_ROW = "data-plane-row";
