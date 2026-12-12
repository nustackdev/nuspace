// What the ⋯ on a plane's header opens (and on a desk's, for the pane on
// screen): the plane menu every desktop pane draws (../../menu/PlaneMenuItems.tsx),
// in a kit DropdownMenu, which the kit draws as a bottom sheet on the phone.
// The same head, facts, run, links, opens and actions, with the phone's own
// policy: no desktop rows (Open to the side, Open in tray), no Close, no view
// flags, no key hints, and Edit cells where the plane has cells to edit.
//
// Every action is the pane's own op, as on desktop's pane: the facts are
// asked for on the pane's node as the menu opens. Rename... and Change
// icon... open the plane dialog (../../menu/PlaneDialog.tsx, mounted by
// ../App.tsx), a bottom sheet too. Delete asks first (../remove.ts), then
// toasts an Undo; the screen then leaves for home, as it does for any plane
// that goes. Add plane inside opens the add menu for a child, made in this
// pane (../sidebar/AddPlaneMenu.tsx). Edit cells enters the mode where a tap
// on a cell opens its options (./editing.ts).

import type { Path } from "@nustackdev/ui-core";
import { DropdownMenu, DropdownMenuContent, pathKey } from "@nustackdev/ui-kit";
import { useCallback, useMemo } from "react";
import { usePaneNames } from "../../core/paths";
import { paramsOf } from "../../core/router";
import { notifyOp } from "../../core/wire";
import { planeMenu } from "../../design";
import type { PlaneEdit } from "../../menu/dialog";
import { type Place, PlaneMenuItems, type PlaneMenuProps } from "../../menu/PlaneMenuItems";
import { dropdownTouchParts } from "../../menu/parts";
import { paneIdOf } from "../../pane/id";
import {
	panePath,
	patchPaneMeta,
	patchPaneTitle,
	usePaneAbsent,
	usePaneCells,
	usePaneHead,
} from "../../pane/state";
import { TITLE_FALLBACK } from "../../pane/titles";
import type { Notify, Ops } from "../../plane/ops";
import { deletedPlane } from "../../refs/toast";
import { openAddPlane } from "../../sidebar/add";
import { confirmPlaneDelete } from "../remove";
import { editCells } from "./editing";

export function PlaneMenu({
	stagePath,
	planeId,
	place,
	open,
	onOpenChange,
}: {
	stagePath: Path;
	planeId: string;
	/** Where the plane shows: solo, or a desk's plane item or strip. */
	place: Place;
	open: boolean;
	onOpenChange: (open: boolean) => void;
}) {
	const menu = usePlaneMenu(stagePath, planeId, place);
	return (
		<DropdownMenu open={open} onOpenChange={onOpenChange}>
			<DropdownMenuContent
				className={planeMenu}
				aria-label={menu.title || TITLE_FALLBACK}
				data-plane-menu={planeId}
			>
				<PlaneMenuItems parts={dropdownTouchParts} {...menu} />
			</DropdownMenuContent>
		</DropdownMenu>
	);
}

/** The plane menu's props for the plane `planeId` on the phone, off its pane's node. */
function usePlaneMenu(stagePath: Path, planeId: string, place: Place): PlaneMenuProps {
	const stageKey = pathKey(stagePath);
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const path = useMemo(() => panePath(stagePath, paneIdOf(planeId)), [stageKey, planeId]);
	const head = usePaneHead(path);
	const cells = usePaneCells(path);
	const absent = usePaneAbsent(path);
	const landed = head != null && !absent;
	const names = usePaneNames(landed ? path : null);
	const notify = useCallback<Notify>(
		(op, args) => notifyOp<Ops, typeof op>(path, op, args),
		[path],
	);

	// No name given, the server names a plane by its id.
	const untitled = head != null && (head.title === "" || head.title === planeId);
	const edit: PlaneEdit | undefined = head
		? {
				name: untitled ? "" : head.title,
				icon: typeof head.meta.icon === "string" ? head.meta.icon : "",
				rename: (next) => {
					patchPaneTitle(path, next);
					notify("plane.rename", { title: next });
				},
				setIcon: (icon) => {
					patchPaneMeta(path, { icon });
					notify("plane.icon", { icon });
				},
			}
		: undefined;
	const title = head?.title || planeId;
	const remove =
		head && !head.system
			? () =>
					void confirmPlaneDelete(title).then((yes) => {
						if (!yes) return;
						notify("plane.delete", {});
						deletedPlane(planeId, title);
					})
			: null;
	// The inspector's cells are read-only: nothing to edit.
	const editable = (cells?.length ?? 0) > 0 && head?.viewer !== "inspector";

	return {
		planeId,
		place,
		title: head?.title ?? "",
		icon: head?.meta.icon,
		names,
		params: () => paramsOf(planeId),
		info: { path, ask: () => notify("plane.info", {}) },
		viewer: head?.viewer,
		landed,
		add: () => openAddPlane({ parent: planeId, pane: planeId }),
		edit,
		restart: () => notify("plane.restart", {}),
		remove,
		editCells: editable ? () => editCells(planeId) : undefined,
	};
}
