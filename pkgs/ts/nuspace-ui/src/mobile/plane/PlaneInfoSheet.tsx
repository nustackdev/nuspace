// What the ⋯ on a plane's header opens (and on a desk's, for the pane on
// screen): one bottom sheet with the plane's facts, desktop's pane menu head
// (../../pane/PlaneInfoBlock.tsx), read-only, then the plane actions of the
// pane menu the phone has, in its groups and order: Restart, and Delete with
// a confirm, not on a system plane; then Rename, Change icon, Add plane
// inside, and Edit cells where it has cells.
//
//   info     the facts and the run, the id, then the actions
//   rename   one input, Save (../RenameForm.tsx)
//   icon     the kit's icon picker, filling the sheet: a pick sets it, Remove
//            puts the default back, as desktop's title icon does
//   delete   the confirm: what goes with it, Delete or Cancel
//
// One sheet whose body changes, so a step never closes one sheet to open the
// next. The facts are asked for as it opens, on the pane's own node, the way
// the pane menu asks (../../plane/info.ts); each open asks again. Every
// action is the pane's own op, as on desktop's pane. Rename and icon land on
// the pane at once and the next head confirms them. A restart closes the
// sheet and the cells run again in place; a delete leaves the screen for
// home, as it does for any plane that goes. Add plane inside closes it and
// opens the add sheet for a child (../sidebar/AddPlaneSheet.tsx). Edit cells
// closes it and enters the mode where a tap on a cell opens its options
// (./editing.ts).

import type { Path } from "@nustackdev/ui-core";
import {
	BottomSheet,
	BottomSheetContent,
	BottomSheetDescription,
	BottomSheetFooter,
	BottomSheetItem,
	BottomSheetSeparator,
	Button,
	DropdownMenuDetail,
	DropdownMenuDetails,
	IconPicker,
	pathKey,
} from "@nustackdev/ui-kit";
import { FilePlus, Pencil, SmilePlus, SquarePen, Trash2 } from "lucide-react";
import type * as React from "react";
import { Fragment, useEffect, useMemo, useState } from "react";
import { notifyOp } from "../../core/wire";
import { RECENT_ICONS } from "../../icon/parse";
import { RESTART, RestartIcon } from "../../menu/openRows";
import { paneIdOf } from "../../pane/id";
import { PlaneInfoBlock } from "../../pane/PlaneInfoBlock";
import {
	clearPanePlaneInfo,
	panePath,
	patchPaneMeta,
	patchPaneTitle,
	usePaneCells,
	usePaneHead,
} from "../../pane/state";
import { TITLE_FALLBACK } from "../../pane/titles";
import type { Ops } from "../../plane/ops";
import { deletedPlane } from "../../refs/toast";
import { openAddPlane } from "../../sidebar/add";
import { RenameForm } from "../RenameForm";
import { editCells } from "./editing";
import { type PlaneInfoAction, planeInfoActions, planeInfoGroup } from "./model";

type Step = "info" | "rename" | "icon" | "delete";

export function PlaneInfoSheet({
	stagePath,
	planeId,
	open,
	onClose,
}: {
	stagePath: Path;
	planeId: string;
	open: boolean;
	onClose: () => void;
}) {
	const stageKey = pathKey(stagePath);
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const path = useMemo(() => panePath(stagePath, paneIdOf(planeId)), [stageKey, planeId]);
	const head = usePaneHead(path);
	const cells = usePaneCells(path);
	const [step, setStep] = useState<Step>("info");

	// Asked for as it opens, from the info step.
	useEffect(() => {
		if (!open) return;
		setStep("info");
		clearPanePlaneInfo(path);
		notifyOp<Ops, "plane.info">(path, "plane.info", {});
	}, [open, path]);

	const title = head?.title || TITLE_FALLBACK;
	const icon = head?.meta.icon;
	const actions = head
		? planeInfoActions(head.system, (cells?.length ?? 0) > 0, head.viewer === "inspector")
		: [];

	const act = (action: PlaneInfoAction) => {
		if (action === "rename" || action === "icon" || action === "delete") {
			setStep(action);
			return;
		}
		onClose();
		if (action === "inside") openAddPlane({ parent: planeId, pane: planeId });
		else if (action === "edit") editCells(planeId);
		else notifyOp<Ops, "plane.restart">(path, "plane.restart", {});
	};
	const rename = (next: string) => {
		onClose();
		if (!next || next === (head?.title ?? "")) return;
		patchPaneTitle(path, next);
		notifyOp<Ops, "plane.rename">(path, "plane.rename", { title: next });
	};
	const setIcon = (next: string) => {
		onClose();
		patchPaneMeta(path, { icon: next });
		notifyOp<Ops, "plane.icon">(path, "plane.icon", { icon: next });
	};

	return (
		<BottomSheet open={open && !!head} onOpenChange={(next) => (next ? null : onClose())}>
			<BottomSheetContent
				title={STEP_TITLE[step]?.(title) ?? title}
				label={title}
				data-plane-info-sheet={step}
			>
				{!head ? null : step === "info" ? (
					<>
						<PlaneInfoBlock panePath={path} planeId={planeId} icon={String(icon ?? "")} />
						<DropdownMenuDetails>
							<DropdownMenuDetail label="ID" mono>
								{planeId}
							</DropdownMenuDetail>
						</DropdownMenuDetails>
						<BottomSheetSeparator />
						<div role="menu">
							{actions.map((action, i) => (
								<Fragment key={action}>
									{i > 0 && planeInfoGroup(actions[i - 1]) !== planeInfoGroup(action) ? (
										<BottomSheetSeparator />
									) : null}
									<ActionRow action={action} onClick={() => act(action)} />
								</Fragment>
							))}
						</div>
					</>
				) : step === "rename" ? (
					<RenameForm title={head.title} onSave={rename} />
				) : step === "icon" ? (
					<IconPicker
						value={typeof icon === "string" ? icon : ""}
						onPick={setIcon}
						onRemove={() => setIcon("")}
						recentKey={RECENT_ICONS}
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
									onClose();
									notifyOp<Ops, "plane.delete">(path, "plane.delete", {});
									deletedPlane(planeId, title);
								}}
							>
								Delete
							</Button>
							<Button variant="ghost" size="lg" onClick={onClose}>
								Cancel
							</Button>
						</BottomSheetFooter>
					</>
				)}
			</BottomSheetContent>
		</BottomSheet>
	);
}

/** The sheet's title on a step other than the facts, from the plane's title. */
const STEP_TITLE: Partial<Record<Step, (title: string) => string>> = {
	rename: () => "Rename plane",
	icon: () => "Change icon",
	delete: (title) => `Delete “${title}”?`,
};

const ACTION_ROWS: Record<PlaneInfoAction, { label: string; icon: React.ReactNode }> = {
	restart: { label: RESTART, icon: <RestartIcon aria-hidden="true" /> },
	delete: { label: "Delete plane", icon: <Trash2 aria-hidden="true" /> },
	rename: { label: "Rename", icon: <Pencil aria-hidden="true" /> },
	icon: { label: "Change icon", icon: <SmilePlus aria-hidden="true" /> },
	inside: { label: "Add plane inside", icon: <FilePlus aria-hidden="true" /> },
	edit: { label: "Edit cells", icon: <SquarePen aria-hidden="true" /> },
};

function ActionRow({ action, onClick }: { action: PlaneInfoAction; onClick: () => void }) {
	const { label, icon } = ACTION_ROWS[action];
	return (
		<BottomSheetItem
			role="menuitem"
			variant={action === "delete" ? "danger" : "default"}
			data-action={action}
			onClick={onClick}
		>
			{icon}
			{label}
		</BottomSheetItem>
	);
}
