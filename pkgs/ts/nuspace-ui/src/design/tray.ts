// The tray (../tray/TrayLayer.tsx). The kit's `TrayStack` draws the bar and the
// windows; this is where it sits and what a window holds.

/**
 * Over the sidebar and the stage, under the scrim (30) and the sidebar (40) of
 * a narrow window and every menu, dialog and toast.
 */
export const shellTray = "z-20";

/** The body of a window: the Viewer fills it, with its own scroller inside. */
export const trayWindow = "flex flex-col overflow-hidden";
