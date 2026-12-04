// The tray on the stage: small panes at its edge, over whatever solo or the
// desk shows. Solo and desk are exclusive; the tray overlays either.
//
// The kit's `TrayStack` draws it: one bar in the bottom right corner with an
// item per plane in the tray, and the open panes laid out bottom, side or
// free, as the bar's menu picks. This layer only feeds it the tray store
// (./store.ts) and takes its changes back. Each item shows the plane's title
// and icon off the space's tree, as the sidebar shows them.
//
// A tray item is a regular pane (../pane/Pane.tsx, `at` the tray) only while
// it is open: the same run, the same visit, the same menu as anywhere. A
// minimized one is a chip in the bar and draws no pane, so its plane is not
// shown (../core/shown.ts) and runs nothing. The kit keeps every item
// mounted; this layer mounts the pane only in an open one.
//
// A tray pane has no pane header: in bottom the open bar item is its header,
// in side and free the kit's slim one. Its more menu holds the two ways out,
// "Open to the side" (into the current desk, or a new desk of two on a solo
// plane) and "Open full" (the plane solo), both closing the tray pane first,
// "Open again in tray" (a second tray on the same plane, this one kept), then
// the pane menu's plane items.
//
// Each tray is keyed by its pane's id (./model.ts): a plane's first tray by
// the plane's id, a plane opened again by a minted one, so one plane can sit
// in several trays and on the stage at once, each pane with its own run.
//
// A plane the stage shows locks its first tray pane (`useLockedTrays`): shut,
// dimmed, "Open on stage" on its item, until the stage lets it go. A tray
// opened again never locks. A plane the space no longer has leaves the tray.
//
// In side, the panel's width goes up to the shell (`onInset`), which pads the
// stage's scrollers by it: the panel sits over the stage, whose layout stays.
//
// Mounted by the shell (../shell/Shell.tsx) beside the stage and outside the
// route, so it stays put across solo, desks and every navigation.

import type { Path } from "@nustackdev/ui-core";
import {
	DropdownMenuItem,
	DropdownMenuSeparator,
	IconMark,
	pathKey,
	Tray,
	TrayActions,
	TrayClose,
	TrayContent,
	TrayHeader,
	TrayMenu,
	TrayStack,
} from "@nustackdev/ui-kit";
import { Maximize2, PanelRight, PictureInPicture2 } from "lucide-react";
import { useMemo } from "react";
import { useCellSpecs } from "../core/stage";
import { trayBody } from "../design";
import { planeMenu } from "../design/menu";
import type { PaneAt } from "../desk/drag";
import { openToTheSide } from "../desk/open";
import { planeIcon } from "../icon/parse";
import { dropdownParts } from "../menu/parts";
import { Pane } from "../pane/Pane";
import { PaneMenuItems, type PaneMenuProps } from "../pane/PaneMenu";
import { panePath, usePaneHead } from "../pane/state";
import { TITLE_FALLBACK } from "../pane/titles";
import type { CellSpec } from "../plane/types";
import { usePlaneTree } from "../sidebar/state";
import type { TreeRow } from "../sidebar/types";
import {
	OPEN_AGAIN_IN_TRAY,
	OPEN_ON_STAGE,
	openTrayPlanes,
	planeOfTray,
	TRAY_LABEL,
} from "./model";
import {
	closeTrayPane,
	setTrayState,
	trayAgain,
	trayLink,
	trayToFull,
	useDropMissingTrays,
	useLockedTrays,
} from "./store";

const TRAY: PaneAt = { kind: "tray" };

/** Move the tray `id` onto the stage to the side of the focused pane. */
export function trayToTheSide(id: string): void {
	const link = trayLink(id);
	closeTrayPane(id);
	openToTheSide(link);
}

export function TrayLayer({
	stagePath,
	sidebarPath,
	inert,
	onInset,
}: {
	stagePath: Path;
	/** The SidebarRef node: the space's tree, for the items' looks and planes gone. */
	sidebarPath: Path | null;
	inert?: boolean;
	/** The side panel's width while it is open over the stage, else 0. */
	onInset?: (inset: number) => void;
}) {
	const { trays, locked } = useLockedTrays();
	useDropMissingTrays(sidebarPath);
	const tree = usePlaneTree(sidebarPath);
	const cellSpecs = useCellSpecs(stagePath);
	const open = new Set(openTrayPlanes(trays, locked, false));

	return (
		<TrayStack
			label={TRAY_LABEL}
			state={trays}
			onStateChange={setTrayState}
			onSideInsetChange={onInset}
			inert={inert}
		>
			{trays.order.map((id) => {
				const plane = planeOfTray(trays, id);
				return (
					<TrayPane
						key={id}
						stagePath={stagePath}
						id={id}
						plane={plane}
						row={tree[plane]}
						open={open.has(id)}
						locked={locked.has(id)}
						cellSpecs={cellSpecs}
					/>
				);
			})}
		</TrayStack>
	);
}

/** One tray: its item off the tree, and while open the pane under the tray pane's header. */
function TrayPane({
	stagePath,
	id,
	plane,
	row,
	open,
	locked,
	cellSpecs,
}: {
	stagePath: Path;
	/** The tray's id, its pane's id. */
	id: string;
	plane: string;
	row: TreeRow | undefined;
	open: boolean;
	locked: boolean;
	cellSpecs: CellSpec[];
}) {
	const stageKey = pathKey(stagePath);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const path = useMemo(() => panePath(stagePath, id), [stageKey, id]);
	const head = usePaneHead(path);
	const title = row?.title || head?.title || TITLE_FALLBACK;
	const glyph = row?.icon || head?.meta.icon;
	const icon = useMemo(() => <IconMark icon={planeIcon(glyph)} />, [glyph]);

	return (
		<Tray id={id} title={title} icon={icon} locked={locked ? OPEN_ON_STAGE : undefined}>
			{open ? (
				<TrayContent className={trayBody}>
					<Pane
						stagePath={stagePath}
						at={TRAY}
						paneId={id}
						planeId={plane}
						cellSpecs={cellSpecs}
						focused
						header={(menu) => <WindowHeader id={id} menu={menu} />}
					/>
				</TrayContent>
			) : null}
		</Tray>
	);
}

/** The tray pane's actions: its more menu (the ways out, then the plane's items) and close. */
function WindowHeader({ id, menu }: { id: string; menu: PaneMenuProps }) {
	return (
		<TrayHeader>
			<TrayActions>
				<TrayMenu contentClassName={planeMenu}>
					<DropdownMenuItem onSelect={() => trayToTheSide(id)}>
						<PanelRight />
						Open to the side
					</DropdownMenuItem>
					<DropdownMenuItem onSelect={() => trayToFull(id)}>
						<Maximize2 />
						Open full
					</DropdownMenuItem>
					<DropdownMenuItem onSelect={() => trayAgain(trayLink(id))}>
						<PictureInPicture2 />
						{OPEN_AGAIN_IN_TRAY}
					</DropdownMenuItem>
					{menu.meta ? (
						<>
							<DropdownMenuSeparator />
							<PaneMenuItems parts={dropdownParts} {...menu} />
						</>
					) : null}
				</TrayMenu>
				<TrayClose />
			</TrayActions>
		</TrayHeader>
	);
}
