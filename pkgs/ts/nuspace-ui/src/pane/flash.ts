// A short flash on a pane: where a focus lands once an open finds its plane
// on screen already (../core/open.ts). The pane's `data-flash` is on for a
// moment and its outline (../design/shell.ts `shellPane`) fades in and out.
//
// The open may move the stage first (another desk item, a tray window
// opening), so the pane is looked for once the next frame has drawn it, and
// once more a frame later.

/** How long the flash stays on, in ms. */
export const FLASH_MS = 600;

const FLASH = "data-flash";

function find(pane: string): HTMLElement | null {
	const panes = document.querySelectorAll<HTMLElement>("[data-pane]");
	return [...panes].find((el) => el.dataset.pane === pane) ?? null;
}

/** Flash the pane `pane` (its `data-pane`) once it is drawn. */
export function flashPane(pane: string, tries = 2): void {
	if (typeof window === "undefined") return;
	requestAnimationFrame(() => {
		const el = find(pane);
		if (!el) {
			if (tries > 1) flashPane(pane, tries - 1);
			return;
		}
		el.setAttribute(FLASH, "");
		window.setTimeout(() => el.removeAttribute(FLASH), FLASH_MS);
	});
}
