// The tray (../tray/TrayLayer.tsx). The kit's `TrayStack` draws the bar and the
// windows; this is where it sits, what a window holds, and how a drop on it
// looks: as any other drop, a light Afterglow wash inside its line.

import { cn } from "@nustackdev/ui-kit";

/**
 * Over the sidebar and the stage, under the scrim (30) and the sidebar (40) of
 * a narrow window and every menu, dialog and toast.
 */
export const shellTray = "z-20";

/** The body of a window: the Viewer fills it, with its own scroller inside. */
export const trayWindow = "flex flex-col overflow-hidden";

/** The same while a Cell is dragged: the text in it would take the drag before the window hears of it. */
export const trayWindowDrop = "[&_[data-viewer]]:pointer-events-none";

/** On the bar or a window that takes a drop. */
export const trayDropMark = "bg-doc-drop ring-doc-drop-line";

/** The same while a window goes along the bar: there only its label, as the line shows where. */
export const trayDropSpot = cn(
	trayDropMark,
	"in-data-[slot=tray-bar]:bg-transparent in-data-[slot=tray-bar]:ring-0",
);

/** And nothing there where it would stay as it is. */
export const trayDropNone = cn(trayDropMark, "in-data-[slot=tray-bar]:hidden");

/** On the bar or a window that takes no drop, saying why: neutral and dashed. */
export const trayDropRefused = cn(
	"bg-bg-hover ring-0 outline-1 -outline-offset-1 outline-dashed outline-text-muted",
	"[&>[data-slot=tray-drop-label]]:border-border-default [&>[data-slot=tray-drop-label]]:bg-bg-elevated",
	"[&>[data-slot=tray-drop-label]]:text-text-secondary",
);

/** That line, on a gap between two items. */
export const trayLine = "pointer-events-none fixed z-20 rounded-full bg-accent";
