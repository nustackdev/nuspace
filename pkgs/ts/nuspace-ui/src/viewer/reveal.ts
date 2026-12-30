// Bringing a Viewer that is there already into view, and saying which it is by
// a short flash. What shows may be about to change, as another item of a desk
// comes, so it is looked for once that is drawn.

/** How long the flash stays, ms. */
const FLASH_MS = 600;

/** On the frame of a Viewer: its Cell. */
export const VIEWER_ATTR = "data-viewer";

/** The Viewer of `cell`, null when it doesn't show. */
export function viewerOf(cell: string, within: ParentNode = document): HTMLElement | null {
	const all = within.querySelectorAll<HTMLElement>(`[${VIEWER_ATTR}]`);
	return [...all].find((el) => el.getAttribute(VIEWER_ATTR) === cell) ?? null;
}

/** The Cell of the Viewer that `el` is in, "" for none. */
export function cellAround(el: Element | null): string {
	return el?.closest(`[${VIEWER_ATTR}]`)?.getAttribute(VIEWER_ATTR) ?? "";
}

/** Scroll to the Viewer of `cell`, only as far as needed. `flash` has it stand out for a moment. */
export function revealViewer(cell: string, flash = false, tries = 2): void {
	requestAnimationFrame(() => {
		const el = viewerOf(cell);
		if (!el) {
			if (tries > 1) revealViewer(cell, flash, tries - 1);
			return;
		}
		const still = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
		el.scrollIntoView?.({
			block: "nearest",
			inline: "nearest",
			behavior: still ? "auto" : "smooth",
		});
		if (!flash) return;
		el.toggleAttribute("data-flash", true);
		setTimeout(() => el.removeAttribute("data-flash"), FLASH_MS);
	});
}
