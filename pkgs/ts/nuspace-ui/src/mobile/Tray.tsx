// The phone's tray panes: the same trays as desktop's
// (../tray/store.ts, kept per device), drawn the touch way.
//
// The kit's `TrayStack` on touch is a bottom sheet with the tab bar for its
// header; minimized it is the mini player, the handle and the header on the
// dock's top edge. It sits in the AppFrame's overlay (./Shell.tsx), so the
// frame is its box. Each tray holds the plane screen (./plane/MobilePlane.tsx)
// without its own header: the sheet's header names it. The more menu has one
// way out, "Move to stage" (the plane on the screen, the tray closed first),
// worded as desktop's plane menu words it (../menu/PlaneMenuItems.tsx).
//
// While minimized the screen pads its bottom by the mini player's height
// (`useTrayBar`, read by ./Stage.tsx), so nothing hides behind it.
//
// The rules are desktop's (../tray/TrayLayer.tsx). A tray shows its plane
// only while it is the sheet's front, minimized or not (the mini player
// keeps it running); the ones behind are tabs and draw nothing. A plane the
// screen shows locks its tab: dimmed, never brought forward, until the screen
// lets it go. A plane the space no longer has leaves the trays.

import type { Path } from "@nustackdev/ui-core";
import {
	DropdownMenuItem,
	pathKey,
	Tray,
	TrayActions,
	TrayClose,
	TrayContent,
	TrayHeader,
	TrayMenu,
	TrayMinimize,
	TrayStack,
} from "@nustackdev/ui-kit";
import { Maximize2 } from "lucide-react";
import { useMemo } from "react";
import { useTypePath } from "../core/regions";
import { useCellSpecs } from "../core/stage";
import { mobileTrayBody } from "../design";
import { planeMenu } from "../design/menu";
import { NodeIcon } from "../icon/NodeIcon";
import { panePath, usePaneHead } from "../pane/state";
import { TITLE_FALLBACK } from "../pane/titles";
import type { CellSpec } from "../plane/types";
import { usePlaneTree } from "../sidebar/state";
import type { TreeRow } from "../sidebar/types";
import { OPEN_ON_STAGE, openTrayPlanes, TRAY_LABEL } from "../tray/model";
import {
	setTrayState,
	trayToFull,
	useDropMissingTrays,
	useLockedTrays,
	useTrays,
} from "../tray/store";
import { MobilePlane } from "./plane/MobilePlane";

/** Whether the mini player shows: trays open and minimized. */
export function useTrayBar(): boolean {
	const trays = useTrays();
	return trays.minimized && trays.order.length > 0;
}

export function MobileTray({ stagePath }: { stagePath: Path }) {
	const { trays, locked } = useLockedTrays();
	const sidebar = useTypePath("SidebarRef");
	useDropMissingTrays(sidebar);
	const tree = usePlaneTree(sidebar);
	const cellSpecs = useCellSpecs(stagePath);
	const open = new Set(openTrayPlanes(trays, locked, true));

	return (
		<TrayStack label={TRAY_LABEL} state={trays} onStateChange={setTrayState}>
			{trays.order.map((plane) => (
				<TrayPlane
					key={plane}
					stagePath={stagePath}
					plane={plane}
					row={tree[plane]}
					open={open.has(plane)}
					locked={locked.has(plane)}
					cellSpecs={cellSpecs}
				/>
			))}
		</TrayStack>
	);
}

/** One tray: its tab off the space's tree, and while open the plane. */
function TrayPlane({
	stagePath,
	plane,
	row,
	open,
	locked,
	cellSpecs,
}: {
	stagePath: Path;
	/** The plane: the tray's id and its pane's (../tray/model.ts). */
	plane: string;
	row: TreeRow | undefined;
	open: boolean;
	locked: boolean;
	cellSpecs: CellSpec[];
}) {
	const stageKey = pathKey(stagePath);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const path = useMemo(() => panePath(stagePath, plane), [stageKey, plane]);
	const head = usePaneHead(path);
	const title = row?.title || head?.title || TITLE_FALLBACK;
	const glyph = row?.icon || head?.meta.icon;
	const icon = useMemo(() => <NodeIcon icon={glyph} id={plane} />, [glyph, plane]);

	return (
		<Tray id={plane} title={title} icon={icon} locked={locked ? OPEN_ON_STAGE : undefined}>
			<TrayHeader>
				<TrayActions>
					<TrayMenu contentClassName={planeMenu}>
						<DropdownMenuItem onSelect={() => trayToFull(plane)}>
							<Maximize2 />
							Move to stage
						</DropdownMenuItem>
					</TrayMenu>
					<TrayMinimize />
					<TrayClose />
				</TrayActions>
			</TrayHeader>
			{open ? (
				<TrayContent className={mobileTrayBody}>
					<MobilePlane
						stagePath={stagePath}
						paneId={plane}
						planeId={plane}
						cellSpecs={cellSpecs}
						active={false}
						titled={false}
						inTray
					/>
				</TrayContent>
			) : null}
		</Tray>
	);
}
