// What every face of a slot shares (./Slot.tsx desktop's and the tray's,
// ../mobile/MobileSlot.tsx the phone's): its head off the data, its body,
// and its leaving once its plane goes. Nothing here is desktop only, so the
// phone draws the same slot without the desktop's chrome.

import type { Path } from "@nustackdev/ui-core";
import { Button } from "@nustackdev/ui-kit";
import { useEffect, useMemo, useRef } from "react";
import { leavePlanes } from "../core/router";
import type { SlotAt } from "../desk/drag";
import { Explorer } from "../explorer/Explorer";
import type { PlaneMenuProps } from "../menu/PlaneMenuItems";
import type { Crumb } from "../plane/base/types";
import { useNode, usePlaneNode, useSpaceLooks } from "../space/store";
import { closeTrayPane } from "../tray/store";
import { useSlotPath } from "./address";
import { Fallback } from "./Fallback";
import type { SlotId } from "./id";
import { useSlotMenu } from "./menu";
import { GoHome, NotFoundBody } from "./NotFound";
import { PlaneBody } from "./PlaneBody";
import { SlotSkeleton } from "./SlotSkeleton";
import { useSlotFallback, useSlotTrail } from "./state";
import { ABSENT_TEXT, TITLE_FALLBACK } from "./titles";
import { viewerOf } from "./viewer";
import { useSlotViewer } from "./viewers";

/** What a slot's header is drawn from, whatever face draws it. */
export type SlotHead = {
	planeId: string;
	/** The plane's title, its id while absent, the fallback while it has none. */
	title: string;
	icon: unknown;
	/** The planes above it, top first. Empty while absent. */
	trail: Crumb[];
	/** Whether the plane landed and is there. */
	landed: boolean;
	close?: () => void;
	menu: PlaneMenuProps;
};

/** The head of slot `slot` showing `plane` at `at`, off the space store and the Slot node. */
export function useSlotHead(shell: Path, at: SlotAt, slot: SlotId, plane: string): SlotHead {
	const path = useSlotPath(shell, slot);
	const node = usePlaneNode(plane);
	const fallback = useSlotFallback(path);
	const absent = fallback?.reason === "absent";
	const looks = useSpaceLooks(useSlotTrail(path));
	const trail = useMemo(
		() => (absent ? [] : looks.map((c) => ({ ...c, title: c.title || TITLE_FALLBACK }))),
		[absent, looks],
	);
	const menu = useSlotMenu({ shell, at, slot, plane });
	return {
		planeId: plane,
		title: absent ? plane : node?.title || TITLE_FALLBACK,
		icon: node?.icon,
		trail,
		landed: node != null && !absent,
		close: menu.close,
		menu,
	};
}

/**
 * What a slot shows under its header, whatever its face: the fallback while
 * the device says so, else the viewer the rule picks, a skeleton until the
 * plane's node lands.
 */
export function SlotBody({
	shell,
	slot,
	plane,
	close,
}: {
	shell: Path;
	slot: SlotId;
	plane: string;
	/** What the absent text offers: Close where the slot has one, else home. */
	close?: () => void;
}) {
	const path = useSlotPath(shell, slot);
	// The viewer is the node's classes: the node alone is held here.
	const node = useNode(plane);
	const fallback = useSlotFallback(path);
	const override = useSlotViewer(slot);
	if (fallback?.reason === "absent") {
		return (
			<NotFoundBody
				text={ABSENT_TEXT}
				action={
					close ? (
						<Button variant="ghost" size="sm" onClick={close}>
							Close
						</Button>
					) : (
						<GoHome />
					)
				}
			/>
		);
	}
	const viewer = viewerOf(override, node);
	if (fallback && viewer === "plane") return <Fallback slot={slot} fallback={fallback} />;
	if (!node) return <SlotSkeleton />;
	if (viewer === "explorer")
		return <Explorer shell={shell} slot={slot} slotPath={path} planeId={plane} />;
	return <PlaneBody shell={shell} slot={slot} plane={plane} />;
}

/**
 * A slot whose plane turns absent leaves: it had the plane, so the plane
 * went. A tray drops it, had or not: one restored on load may name a plane
 * gone since.
 */
export function useLeaveWhenAbsent(
	path: Path,
	at: SlotAt,
	slot: SlotId,
	plane: string,
	landed: boolean,
) {
	const absent = useSlotFallback(path)?.reason === "absent";
	const inTray = at.kind === "tray";
	const had = useRef(false);
	useEffect(() => {
		if (landed) had.current = true;
	}, [landed]);
	useEffect(() => {
		if (!absent) return;
		if (inTray) closeTrayPane(slot);
		else if (had.current) leavePlanes([plane], true);
	}, [absent, plane, slot, inTray]);
}
