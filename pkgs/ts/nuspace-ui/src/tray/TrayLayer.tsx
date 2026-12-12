// The tray: small slots over whatever solo or the desk shows. Solo and desk
// are exclusive; the tray overlays either.
//
// The kit's `TrayStack` draws it: one bar in the bottom right corner with an
// item per plane in the tray, and the open windows laid out bottom, side or
// free, as the bar's menu picks. This layer only feeds it the tray store
// (./store.ts) and takes its changes back. Each item shows the plane's title
// and icon off the space store, as every surface names a plane.
//
// A tray item is a regular slot (../slot/Slot.tsx, `at` the tray) only while
// it is open: the same run, the same visit, the same menu as anywhere. A
// minimized one is a chip in the bar and draws no slot, so its plane is not
// shown (../slot/shown.ts) and runs nothing. The kit keeps every item
// mounted; this layer mounts the slot only in an open one.
//
// A tray slot has no slot header: in bottom the open bar item is its header,
// in side and free the kit's slim one. Its `...` and a right-click on that
// header open the plane menu (../menu/PlaneMenuItems.tsx), the one every
// slot builds (../slot/menu.ts), placed in the tray: its open rows take the
// plane out of the tray to where they go (../core/open.ts); Close takes it
// out of the tray, as the header's X does. A link in the slot points the
// tray at its plane in place.
//
// The tray holds each plane once, keyed by the plane's id, which is its
// slot's id too (./model.ts): a plane moving between the stage and the tray
// keeps its slot and its run.
//
// A plane the stage comes to show leaves the tray (`useStageTrays`), and so
// does a plane the space no longer has.
//
// Drag and drop, the kit's (`TrayStack` `drop`, `Tray` `drag`), on the one
// model of the stage and the sidebar (../desk/dnd.ts):
//
//   a drop on the bar   "Open in tray", as the plane menu's row (dnd
//                       `openDropped`): off the stage if it is there, its
//                       window raised and flashed if in the tray already.
//                       The bar is ringed, saying so, and an empty bar
//                       shows while a drag is on
//   a drop on a window  "Replace": the window shows the plane in place, its
//                       slot, size and place kept, as a link there does (dnd
//                       `dropOnTray`). The plane leaves the stage or its own
//                       window; the one it replaces leaves the tray. Onto
//                       its own window, a flash
//   a drag of a tray    its bar item, and in side its window's header: the
//                       plane with the tray's params. Landing on the stage
//                       or in a desk it leaves the tray (dnd `onScreen`)
//
// Where the panes go is the kit's; this layer only names the boxes. Bottom
// and side keep to the stage (`stage`, the shell's `<main>`); free panes
// keep to the window, the sidebar included, and snap to the stage's left
// edge (the sidebar's) as well as the window's edges. What the docked panes
// cover goes up to the shell (`onInset`, `onBottomInset`), which hands it to
// the stage (../shell/Shell.tsx).
//
// Mounted by the shell at its root, over the sidebar and the stage and
// outside the route, so it stays put across solo, desks and every
// navigation.

import type { Path } from "@nustackdev/ui-core";
import {
	shownWindows,
	Tray,
	TrayActions,
	TrayClose,
	TrayContent,
	type TrayDrag,
	type TrayDrop,
	TrayHeader,
	TrayMenu,
	TrayStack,
} from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { trayBody, trayDropMark } from "../design";
import { planeMenu } from "../design/menu";
import {
	canOpen,
	dragging,
	dropOnTray,
	endDrag,
	ITEM_MIME,
	openDropped,
	PANE_MIME,
	PLANE_MIME,
	readDrag,
	writePlane,
} from "../desk/dnd";
import { type SlotAt, setDragChip } from "../desk/drag";
import { NodeIcon } from "../icon/NodeIcon";
import { OPEN_ROWS } from "../menu/openRows";
import { PlaneMenuItems, type PlaneMenuProps } from "../menu/PlaneMenuItems";
import { contextParts, dropdownParts } from "../menu/parts";
import { Slot } from "../slot/Slot";
import { TITLE_FALLBACK } from "../slot/titles";
import { useSpaceNode } from "../space/store";
import { TRAY_LABEL } from "./model";
import { setTrayState, trayLink, useDropMissingTrays, useStageTrays } from "./store";

const TRAY: SlotAt = { kind: "tray" };

const PLANE_TYPES = [PLANE_MIME, ITEM_MIME, PANE_MIME];

/** What a drop on a tray window says: the window's plane is replaced. */
export const REPLACE = "Replace";

/**
 * The tray as a drop target: a drag of a plane, an item or a pane that may
 * go there (dnd `canOpen`). On the bar "Open in tray", raised where it is in
 * the tray already; on a window "Replace" (see the top).
 */
const TRAY_DROP: TrayDrop = {
	accepts: (types) => types.some((t) => PLANE_TYPES.includes(t)) && canOpen(dragging(), "tray"),
	onDrop: (data, on) => {
		const payload = readDrag(data);
		endDrag();
		if (!payload) return;
		if (on.tray) dropOnTray(payload, on.tray);
		else openDropped(payload, "tray");
	},
	windows: true,
	label: OPEN_ROWS.tray,
	windowLabel: REPLACE,
	markClassName: trayDropMark,
};

/** The kit's marks for a tray's icon and title, in its bar item and its header: the drag chip's. */
const TRAY_MARKS = { icon: "[data-slot=tray-icon] > *", title: "[data-slot=tray-title]" };

/** A tray's drag: the plane with the params its tray shows. */
function trayDrag(plane: string): TrayDrag {
	return {
		onDragStart: (e) => {
			setDragChip(e, TRAY_MARKS);
			writePlane(e.dataTransfer, trayLink(plane));
		},
		onDragEnd: endDrag,
	};
}

export function TrayLayer({
	stagePath,
	stage,
	className,
	inert,
	onInset,
	onBottomInset,
}: {
	/** The ShellRef node: every slot hangs under it. */
	stagePath: Path;
	/** The stage's box: the docked panes keep to it, free ones snap to its edges. */
	stage?: HTMLElement | null;
	className?: string;
	inert?: boolean;
	/** How far the side panel reaches in from the stage's right while open, else 0. */
	onInset?: (inset: number) => void;
	/** How far the bottom panes reach up from the stage's bottom while open, else 0. */
	onBottomInset?: (inset: number) => void;
}) {
	const trays = useStageTrays();
	useDropMissingTrays();
	const open = new Set(shownWindows(trays, new Set(trays.order)));
	const bounds = useMemo(
		(): { docked: HTMLElement | "parent" } => ({ docked: stage ?? "parent" }),
		[stage],
	);
	const snapTo = useMemo(() => (stage ? [stage] : []), [stage]);

	return (
		<TrayStack
			label={TRAY_LABEL}
			state={trays}
			onStateChange={setTrayState}
			bounds={bounds}
			snapTo={snapTo}
			onSideInsetChange={onInset}
			onBottomInsetChange={onBottomInset}
			className={className}
			inert={inert}
			drop={TRAY_DROP}
		>
			{trays.order.map((plane) => (
				<TraySlot key={plane} shell={stagePath} plane={plane} open={open.has(plane)} />
			))}
		</TrayStack>
	);
}

/** One tray: its item off the space store, and while open the slot under the tray's header. */
function TraySlot({
	shell,
	plane,
	open,
}: {
	shell: Path;
	/** The plane: the tray's id and its slot's (../tray/model.ts). */
	plane: string;
	open: boolean;
}) {
	const node = useSpaceNode(plane);
	const title = node?.title || TITLE_FALLBACK;
	const glyph = node?.icon;
	const icon = useMemo(() => <NodeIcon icon={glyph} id={plane} />, [glyph, plane]);
	const drag = useMemo(() => trayDrag(plane), [plane]);

	return (
		<Tray id={plane} title={title} icon={icon} drag={drag}>
			{open ? (
				<TrayContent className={trayBody}>
					<Slot
						shell={shell}
						at={TRAY}
						slot={plane}
						plane={plane}
						focused
						header={(head) => <WindowHeader menu={head.menu} />}
					/>
				</TrayContent>
			) : null}
		</Tray>
	);
}

/** The tray slot's actions, its `...` and close, and the plane menu on a right-click on its header. */
function WindowHeader({ menu }: { menu: PlaneMenuProps }) {
	return (
		<TrayHeader menu={<PlaneMenuItems parts={contextParts} {...menu} />} menuClassName={planeMenu}>
			<TrayActions>
				<TrayMenu contentClassName={planeMenu}>
					<PlaneMenuItems parts={dropdownParts} {...menu} />
				</TrayMenu>
				<TrayClose />
			</TrayActions>
		</TrayHeader>
	);
}
