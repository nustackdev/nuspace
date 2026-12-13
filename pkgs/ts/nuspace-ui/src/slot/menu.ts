// A slot's plane menu: the props of ../menu/PlaneMenuItems.tsx for the plane
// a slot shows, built once for every face (desktop's header, a tray's, the
// phone's sheet).
//
// Every write is a SpaceRef core op (../space/ref.ts): the same rename, icon
// and delete a sidebar row sends, by id, never by where the menu is. The
// head (title, icon, path) is the space store's. Restart is the slot's own
// (ShellRef `slot.restart`, a new run). The plane's View settings are its
// prog's, not the menu's (task-204 protocol v2).

import type { Path } from "@nustackdev/ui-core";
import { useSlotNames } from "../core/paths";
import type { SlotAt } from "../desk/drag";
import type { PlaneEdit } from "../menu/dialog";
import type { PlaneMenuProps } from "../menu/PlaneMenuItems";
import { deletedPlane } from "../refs/toast";
import { openAddPlane } from "../sidebar/add";
import { removeNodes, renameNode, setNodeIcon } from "../space/ref";
import { useSpaceNode } from "../space/store";
import { useSlotPath } from "./address";
import type { SlotId } from "./id";
import { closeOf, placeOf, slotParams } from "./place";
import { sendShell } from "./shown";
import { useSlotFallback } from "./state";
import { viewerOf } from "./viewer";
import { useSlotViewer } from "./viewers";

/** Delete `plane` (a child of `parent`) and everything under it, and toast an Undo. */
export function deleteFromSlot(plane: string, parent: string, title: string): void {
	removeNodes([plane], parent);
	deletedPlane(plane, parent, title);
}

/** The plane menu of slot `slot` showing `plane` at `at`. */
export function useSlotMenu({
	shell,
	at,
	slot,
	plane,
	inTray = at.kind === "tray",
}: {
	shell: Path;
	at: SlotAt;
	slot: SlotId;
	plane: string;
	inTray?: boolean;
}): PlaneMenuProps {
	const path = useSlotPath(shell, slot);
	const node = useSpaceNode(plane);
	const fallback = useSlotFallback(path);
	const override = useSlotViewer(slot);
	const landed = node != null && fallback?.reason !== "absent";
	const names = useSlotNames(landed ? path : null, plane);
	const parent = node?.parent ?? "";
	const title = node?.title ?? "";

	// No name given, the server names a plane by its id.
	const untitled = node != null && (title === "" || title === plane);
	const edit: PlaneEdit | undefined = node
		? {
				name: untitled ? "" : title,
				icon: node.icon,
				rename: (next) => renameNode(plane, parent, next),
				setIcon: (icon) => setNodeIcon(plane, icon),
			}
		: undefined;

	return {
		planeId: plane,
		place: placeOf(at),
		title,
		icon: node?.icon,
		names,
		params: () => slotParams(at, plane, slot),
		info: { parent, slot },
		viewer: node ? viewerOf(override, node) : undefined,
		landed,
		close: closeOf(at, plane, slot),
		add: () => openAddPlane({ parent: plane, pane: plane, tray: inTray }),
		edit,
		restart: () => sendShell(shell, "slot.restart", { slot }),
		remove: node && !node.system ? () => deleteFromSlot(plane, parent, title || plane) : undefined,
	};
}
