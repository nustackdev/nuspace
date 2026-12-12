// Whether the sidebar screen is open: a mark on the history entry (the kit's
// `History.pushMark`), not a flag of its own.
//
// Open is "the entry carries the sidebar mark". So the browser's back closes
// the sidebar (and Android's back button, and the iOS edge swipe), forward
// opens it again, and nothing keeps a flag in step with the url. The sidebar
// screen (./MobileSidebar.tsx) is a kit Screen bound to the mark; the dock's
// ☰ toggles it.
//
// Leaving through a row (`leaveThen`) closes it first and only then moves
// on, so the stack reads [plane A, plane B] and never [A, A with the
// sidebar, B], where back from B would open the sidebar again. A reload
// while open lands on a marked entry with nothing under it; the shell
// settles the marks on mount.

import { History, useMark } from "@nustackdev/ui-kit";

/** The mark the sidebar's entry carries. */
export const SIDEBAR_MARK = "sidebar";

/** Whether the sidebar is open, re-rendering as it opens and closes. */
export function useSidebarOpen(): boolean {
	return useMark(SIDEBAR_MARK) !== undefined;
}

/** Whether the sidebar is open now. */
export function sidebarOpen(): boolean {
	return History.mark(SIDEBAR_MARK) !== undefined;
}

/** Open the sidebar: the entry pushed again with the mark. Open: nothing. */
export function openSidebar(): void {
	History.pushMark(SIDEBAR_MARK);
}

/** Close the sidebar: back off its entry. Closed: nothing. */
export function closeSidebar(): void {
	History.dropMark(SIDEBAR_MARK);
}

/** Open or close it. */
export function toggleSidebar(): void {
	if (sidebarOpen()) closeSidebar();
	else openSidebar();
}

/** Close the sidebar, then run `then` (a navigation) once it has. Closed already: `then` at once. */
export function leaveThen(then: () => void): void {
	History.dropMark(SIDEBAR_MARK, then);
}
