// What rides under the pointer while something is dragged: a chip of its icon
// and its name, the same for every drag.

import type * as React from "react";
import { dragChip } from "../design";

/**
 * The one drag image, for every drag source: a chip (design `dragChip`) of
 * the icon marked `data-drag-icon` and the text marked `data-drag-title`
 * under the grabbed element, not the browser's snapshot of the whole thing.
 * The icon may be carried hidden, and the chip shows it.
 * Drawn off screen, taken as the image, removed once the drag has it. A
 * source with neither mark keeps the browser's image.
 */
export function setDragChip(e: React.DragEvent, marks: ChipMarks = DRAG_MARKS): void {
	const from = e.currentTarget;
	if (!(from instanceof HTMLElement) || !e.dataTransfer.setDragImage) return;
	setChipImage(
		e.dataTransfer,
		from.querySelector(marks.icon),
		from.querySelector(marks.title)?.textContent ?? "",
	);
}

/**
 * The chip of `icon` and `text` as the drag's image: drawn off screen, taken,
 * removed once the drag has it. Neither: the browser's image stays.
 */
export function setChipImage(data: DataTransfer, icon: Element | null, text: string): void {
	if ((!icon && !text) || !data.setDragImage) return;
	const chip = dragChipOf(icon, text);
	document.body.append(chip);
	data.setDragImage(chip, CHIP_GRAB, CHIP_GRAB);
	setTimeout(() => chip.remove());
}

/** Where a drag source marks its icon and its title, as selectors under it. */
export type ChipMarks = { icon: string; title: string };

/** The marks nuspace's own sources carry. */
const DRAG_MARKS: ChipMarks = { icon: "[data-drag-icon]", title: "[data-drag-title]" };

/** Where the pointer holds the chip, px from its top left, both ways. */
export const CHIP_GRAB = 14;

/**
 * The chip itself (design `dragChip`): a copy of `icon` when given, shown
 * even when it was carried hidden, then `text`. Not yet in the document.
 * A native drag takes it as its image (`setDragChip`); a pointer drag
 * carries it under the pointer itself.
 */
export function dragChipOf(icon: Element | null, text: string): HTMLElement {
	const chip = document.createElement("div");
	chip.className = dragChip;
	chip.dataset.dragChip = "";
	if (icon) {
		const shown = icon.cloneNode(true) as Element;
		shown.removeAttribute("hidden");
		chip.append(shown);
	}
	const title = document.createElement("span");
	title.className = "truncate";
	title.textContent = text;
	chip.append(title);
	return chip;
}
