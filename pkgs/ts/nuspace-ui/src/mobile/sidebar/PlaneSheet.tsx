// What a long-press on a plane row opens: one bottom sheet, three steps.
//
//   actions   desktop's tree row menu, in its groups and order: the open
//             rows (Open is full, so no Open in full) but Open to the
//             side, with their labels and icons (../../menu/openRows.ts
//             `phoneRows`), then Delete plane (none on a system plane),
//             then Rename..., Add plane inside
//   rename    one input, Save; the title as it is now, selected (../RenameForm.tsx)
//   delete    the confirm: what goes with it, Delete or Cancel
//
// One sheet whose body changes, so a step never closes one sheet to open the
// next. An open row closes the sidebar first, as a row's tap does
// (./open.ts), then goes where desktop's goes (../../core/open.ts). The ops are
// desktop's (../../sidebar/ops.ts); delete toasts an Undo like desktop's row
// delete does. Deleting what the screen shows closes the
// sidebar first: the screen then leaves for home from a plain entry, and
// back never lands on a sidebar over a plane that is gone.

import {
	BottomSheet,
	BottomSheetContent,
	BottomSheetDescription,
	BottomSheetFooter,
	BottomSheetItem,
	BottomSheetSeparator,
	Button,
} from "@nustackdev/ui-kit";
import { Pen, Plus, Trash2 } from "lucide-react";
import { Fragment, type ReactNode } from "react";
import { focusedRoute } from "../../core/router";
import { OPEN_ACTS, OPEN_ICONS, OPEN_ROWS, type PhoneRow, phoneRows } from "../../menu/openRows";
import { openAddPlane } from "../../sidebar/add";
import type { Notify } from "../../sidebar/ops";
import { deletePlane } from "../../sidebar/remove";
import { subtreeOf } from "../../sidebar/tree";
import type { PlaneTree } from "../../sidebar/types";
import { RenameForm } from "../RenameForm";
import { planeActionGroup, planeActions } from "./model";
import { leaveThen } from "./open";

/** The row pressed, and the step its sheet is on. */
export type Pressed = { id: string; step: "actions" | "rename" | "delete" } | null;

export function PlaneSheet({
	tree,
	pressed,
	onPressed,
	notify,
}: {
	tree: PlaneTree;
	pressed: Pressed;
	onPressed: (next: Pressed) => void;
	notify: Notify;
}) {
	// Closing clears `pressed`; the kit's sheet holds its body as it slides away.
	const row = pressed ? tree[pressed.id] : undefined;
	const title = row?.title || "Untitled";
	const close = () => onPressed(null);

	return (
		<BottomSheet open={pressed !== null} onOpenChange={(open) => (open ? null : close())}>
			<BottomSheetContent
				title={
					pressed?.step === "delete"
						? `Delete “${title}”?`
						: pressed?.step === "rename"
							? "Rename plane"
							: title
				}
				label={title}
				data-plane-sheet={pressed?.step ?? ""}
			>
				{!pressed || !row ? null : pressed.step === "actions" ? (
					<Actions
						actions={planeActions(tree, pressed.id, phoneRows(pressed.id, true))}
						onOpen={(row) => {
							const id = pressed.id;
							close();
							leaveThen(() => OPEN_ACTS[row](id));
						}}
						onRename={() => onPressed({ id: pressed.id, step: "rename" })}
						onInside={() => {
							close();
							openAddPlane({ parent: pressed.id });
						}}
						onDelete={() => onPressed({ id: pressed.id, step: "delete" })}
					/>
				) : pressed.step === "rename" ? (
					<RenameForm
						title={row.title}
						onSave={(next) => {
							if (next && next !== row.title)
								notify("plane.rename", { plane_id: pressed.id, title: next });
							close();
						}}
					/>
				) : (
					<>
						<BottomSheetDescription>
							Every cell on it and every plane inside it go too.
						</BottomSheetDescription>
						<BottomSheetFooter>
							<Button
								variant="destructive"
								size="lg"
								onClick={() => {
									const id = pressed.id;
									close();
									// On screen (or under it): closed first, so the move home lands on a plain entry.
									if (subtreeOf(tree, id).includes(focusedRoute()))
										leaveThen(() => deletePlane(notify, id, title));
									else deletePlane(notify, id, title);
								}}
							>
								Delete
							</Button>
							<Button variant="ghost" size="lg" onClick={close}>
								Cancel
							</Button>
						</BottomSheetFooter>
					</>
				)}
			</BottomSheetContent>
		</BottomSheet>
	);
}

function Actions({
	actions,
	onOpen,
	onRename,
	onInside,
	onDelete,
}: {
	actions: ReturnType<typeof planeActions>;
	onOpen: (row: PhoneRow) => void;
	onRename: () => void;
	onInside: () => void;
	onDelete: () => void;
}) {
	const item = (action: (typeof actions)[number]): ReactNode => {
		if (action === "rename")
			return (
				<BottomSheetItem key={action} role="menuitem" onClick={onRename}>
					<Pen aria-hidden="true" />
					Rename…
				</BottomSheetItem>
			);
		if (action === "inside")
			return (
				<BottomSheetItem key={action} role="menuitem" onClick={onInside}>
					<Plus aria-hidden="true" />
					Add plane inside
				</BottomSheetItem>
			);
		if (action === "delete")
			return (
				<BottomSheetItem key={action} role="menuitem" variant="danger" onClick={onDelete}>
					<Trash2 aria-hidden="true" />
					Delete plane
				</BottomSheetItem>
			);
		const Icon = OPEN_ICONS[action];
		return (
			<BottomSheetItem key={action} role="menuitem" onClick={() => onOpen(action)}>
				<Icon aria-hidden="true" />
				{OPEN_ROWS[action]}
			</BottomSheetItem>
		);
	};
	return (
		<div role="menu">
			{actions.map((action, i) => (
				<Fragment key={action}>
					{i > 0 && planeActionGroup(actions[i - 1]) !== planeActionGroup(action) ? (
						<BottomSheetSeparator />
					) : null}
					{item(action)}
				</Fragment>
			))}
		</div>
	);
}
