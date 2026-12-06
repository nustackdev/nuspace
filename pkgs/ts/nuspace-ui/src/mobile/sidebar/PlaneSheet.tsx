// What a long-press on a plane row opens: one bottom sheet, three steps.
//
//   actions   Open in tray (not for the plane on the screen),
//             Rename, Add plane inside, Delete (no delete on a system plane)
//   rename    one input, Save; the title as it is now, selected (../RenameForm.tsx)
//   delete    the confirm: what goes with it, Delete or Cancel
//
// One sheet whose body changes, so a step never closes one sheet to open the
// next. A tray pane closes the sidebar first, as a row's open does
// (./open.ts), then puts the plane in the tray (../../tray/store.ts). The ops are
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
	Button,
} from "@nustackdev/ui-kit";
import { FilePlus, Pencil, PictureInPicture2, Trash2 } from "lucide-react";
import { focusedRoute } from "../../core/router";
import { openAddPlane } from "../../sidebar/add";
import type { Notify } from "../../sidebar/ops";
import { deletePlane } from "../../sidebar/remove";
import { subtreeOf } from "../../sidebar/tree";
import type { PlaneTree } from "../../sidebar/types";
import { trayPlane } from "../../tray/store";
import { RenameForm } from "../RenameForm";
import { planeActions } from "./model";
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
						actions={planeActions(tree, pressed.id, focusedRoute() === pressed.id)}
						onTray={() => {
							const id = pressed.id;
							close();
							leaveThen(() => trayPlane({ plane: id, params: {} }));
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
	onTray,
	onRename,
	onInside,
	onDelete,
}: {
	actions: ReturnType<typeof planeActions>;
	onTray: () => void;
	onRename: () => void;
	onInside: () => void;
	onDelete: () => void;
}) {
	return (
		<div role="menu">
			{actions.map((action) =>
				action === "tray" ? (
					<BottomSheetItem key={action} role="menuitem" onClick={onTray}>
						<PictureInPicture2 aria-hidden="true" />
						Open in tray
					</BottomSheetItem>
				) : action === "rename" ? (
					<BottomSheetItem key={action} role="menuitem" onClick={onRename}>
						<Pencil aria-hidden="true" />
						Rename
					</BottomSheetItem>
				) : action === "inside" ? (
					<BottomSheetItem key={action} role="menuitem" onClick={onInside}>
						<FilePlus aria-hidden="true" />
						Add plane inside
					</BottomSheetItem>
				) : (
					<BottomSheetItem key={action} role="menuitem" variant="danger" onClick={onDelete}>
						<Trash2 aria-hidden="true" />
						Delete
					</BottomSheetItem>
				),
			)}
		</div>
	);
}
