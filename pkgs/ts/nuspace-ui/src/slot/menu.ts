// A slot's plane menu: the props of ../menu/PlaneMenuItems.tsx for the plane
// a slot shows, built once for every face (desktop's header, a tray's, the
// phone's sheet).
//
// Every write is a SpaceRef core op (../space/ref.ts): the same rename, icon
// and delete a sidebar row sends, by id, never by where the menu is. The
// head (title, icon, path) is the space store's. Restart is the slot's own
// (ShellRef `slot.restart`, a new run). The view group is the plane's kept
// props, read off its PlaneRef and sent to its prog as the PlaneRef's `prop`
// event: offered only while the prog listens for it.

import type { Path } from "@nustackdev/ui-core";
import { emit, pathKey, useProps } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { useSlotNames } from "../core/paths";
import { useWatched } from "../core/watched";
import type { SlotAt } from "../desk/drag";
import type { PlaneEdit } from "../menu/dialog";
import type { PlaneMenuProps } from "../menu/PlaneMenuItems";
import type { PlaneView } from "../menu/ViewRows";
import { deletedPlane } from "../refs/toast";
import { openAddPlane } from "../sidebar/add";
import { removeNodes, renameNode, setNodeIcon } from "../space/ref";
import { useSpaceNode } from "../space/store";
import { uiPath, useSlotPath } from "./address";
import type { SlotId } from "./id";
import { closeOf, placeOf, slotParams } from "./place";
import { sendShell } from "./shown";
import { useSlotFallback } from "./state";
import { viewerOf } from "./viewer";
import { useSlotViewer } from "./viewers";

/** The kept props the view group reads off the PlaneRef. */
const VIEW_KEYS = ["editable", "width"] as const;

/** Delete `plane` (a child of `parent`) and everything under it, and toast an Undo. */
export function deleteFromSlot(plane: string, parent: string, title: string): void {
	removeNodes([plane], parent);
	deletedPlane(plane, parent, title);
}

/** The plane's kept props as the view group shows them, and the event that sets them. Undefined while the prog does not listen. */
export function usePlaneView(shell: Path, slot: SlotId, plane: string): PlaneView | undefined {
	const key = pathKey(shell);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const at = useMemo(() => uiPath(shell, slot, plane), [key, slot, plane]);
	const props = useProps(at);
	const listens = useWatched(at, "prop");
	const editable = props.editable;
	const width = props.width;
	return useMemo(
		() =>
			listens
				? {
						values: { editable: editable === true, width: width ?? "doc" },
						onChange: (patch) => {
							for (const [name, value] of Object.entries(patch)) {
								if ((VIEW_KEYS as readonly string[]).includes(name))
									emit(at, "prop", { name, value });
							}
						},
					}
				: undefined,
		[at, listens, editable, width],
	);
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
	const view = usePlaneView(shell, slot, plane);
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
		view,
		remove: node && !node.system ? () => deleteFromSlot(plane, parent, title || plane) : undefined,
	};
}
