// One cell on the phone: its bare CellFrame (../../cellframe/CellFrame.tsx),
// what its program draws and nothing else. No gutter, no grip, no source
// editor: the source opens read-only from the cell's options (./CellMenu.tsx).
// The frame keeps its error in place (the cell draws it), its skeleton and
// its "No view" line, as on desktop.
//
// Browsing, a cell takes no gesture of its own: a touch is its content's, and
// a long-press is the phone's (select, copy, look up). Editing cells
// (./editing.ts), its content is inert and the whole cell is one button that
// opens its options, its outline saying so.

import type { Path } from "@nustackdev/ui-core";
import type * as React from "react";
import { CellFrame } from "../../cellframe/CellFrame";
import { mobileCell } from "../../design";
import { cellKey, useEntry } from "../../space/store";

export function MobileCell({
	shell,
	slot,
	plane,
	id,
	pressed,
	editing,
	onOptions,
}: {
	/** The ShellRef node, the slot and the plane its frame draws in. */
	shell: Path;
	slot: string;
	plane: string;
	/** The cell. Its name, for the options button's label, is held while cells are edited. */
	id: string;
	/** Its options menu is open. */
	pressed: boolean;
	/** The plane's cells are being edited: a tap opens its options. */
	editing: boolean;
	onOptions: () => void;
}) {
	const name = useEntry(editing ? cellKey(plane, id) : null)?.name ?? "";
	// One shape either way, so going in and out of editing never remounts
	// what the cell draws: only the outer props and the inner inert change.
	const button = editing
		? ({
				role: "button",
				tabIndex: 0,
				"aria-label": name ? `Options for ${name}` : "Cell options",
				"aria-haspopup": "dialog",
				onClick: onOptions,
				onKeyDown: (e: React.KeyboardEvent<HTMLDivElement>) => {
					if (e.key !== "Enter" && e.key !== " ") return;
					e.preventDefault();
					onOptions();
				},
			} as const)
		: {};
	return (
		<div
			data-cell-options={id}
			data-editing={editing ? "" : undefined}
			className={mobileCell(pressed, editing)}
			{...button}
		>
			<div inert={editing}>
				<CellFrame shell={shell} slot={slot} plane={plane} id={id} frame="bare" />
			</div>
		</div>
	);
}
