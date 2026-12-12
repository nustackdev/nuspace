// The phone asks before a delete: the one confirm dialog (../core/confirm.ts,
// mounted by ./App.tsx), which the kit draws as a bottom sheet. Desktop
// deletes at once and toasts an Undo; the phone does both, the Undo after the
// yes, since a thumb hits a menu row by accident more often than a pointer.

import { confirm } from "../core/confirm";

/** Ask before deleting the plane titled `title`. True on Delete. */
export function confirmPlaneDelete(title: string): Promise<boolean> {
	return confirm({
		title: `Delete “${title}”?`,
		description: "Every cell on it and every plane inside it go too.",
		action: "Delete",
	});
}

/** Ask before deleting a cell. True on Delete. */
export function confirmCellDelete(): Promise<boolean> {
	return confirm({
		title: "Delete this cell?",
		description: "Its program and what it drew go with it.",
		action: "Delete",
	});
}
