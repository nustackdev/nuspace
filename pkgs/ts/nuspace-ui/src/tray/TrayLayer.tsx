// The tray: small panes over whatever solo or the desk shows. Solo and desk
// are exclusive; the tray overlays either.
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
// in side and free the kit's slim one. Its `...` and a right-click on that
// header open the plane menu (../menu/PlaneMenuItems.tsx), the one every
// pane builds (../pane/Pane.tsx), placed in the tray: its ways out are moves,
// "Move to stage" (the plane solo) and "Move to the side" (into the current
// desk, or a new desk of two on a solo plane), both closing the tray pane
// first; Close takes it out of the tray, as the header's X does.
//
// The tray holds each plane once, keyed by the plane's id, which is its
// pane's id too (./model.ts): a plane moving between the stage and the tray
// keeps its pane and its run.
//
// A plane the stage shows locks its tray pane (`useLockedTrays`): shut,
// dimmed, "Open on stage" on its item, until the stage lets it go. A plane
// the space no longer has leaves the tray.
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
	pathKey,
	Tray,
	TrayActions,
	TrayClose,
	TrayContent,
	TrayHeader,
	TrayMenu,
	TrayStack,
} from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { useCellSpecs } from "../core/stage";
import { trayBody } from "../design";
import { planeMenu } from "../design/menu";
import type { PaneAt } from "../desk/drag";
import { NodeIcon } from "../icon/NodeIcon";
import { PlaneMenuItems, type PlaneMenuProps } from "../menu/PlaneMenuItems";
import { contextParts, dropdownParts } from "../menu/parts";
import { Pane } from "../pane/Pane";
import { panePath, usePaneHead } from "../pane/state";
import { TITLE_FALLBACK } from "../pane/titles";
import type { CellSpec } from "../plane/types";
import { usePlaneTree } from "../sidebar/state";
import type { TreeRow } from "../sidebar/types";
import { OPEN_ON_STAGE, openTrayPlanes, TRAY_LABEL } from "./model";
import { setTrayState, useDropMissingTrays, useLockedTrays } from "./store";

const TRAY: PaneAt = { kind: "tray" };

export function TrayLayer({
	stagePath,
	sidebarPath,
	stage,
	className,
	inert,
	onInset,
	onBottomInset,
}: {
	stagePath: Path;
	/** The SidebarRef node: the space's tree, for the items' looks and planes gone. */
	sidebarPath: Path | null;
	/** The stage's box: the docked panes keep to it, free ones snap to its edges. */
	stage?: HTMLElement | null;
	className?: string;
	inert?: boolean;
	/** How far the side panel reaches in from the stage's right while open, else 0. */
	onInset?: (inset: number) => void;
	/** How far the bottom panes reach up from the stage's bottom while open, else 0. */
	onBottomInset?: (inset: number) => void;
}) {
	const { trays, locked } = useLockedTrays();
	useDropMissingTrays(sidebarPath);
	const tree = usePlaneTree(sidebarPath);
	const cellSpecs = useCellSpecs(stagePath);
	const open = new Set(openTrayPlanes(trays, locked, false));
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
		>
			{trays.order.map((plane) => (
				<TrayPane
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

/** One tray: its item off the tree, and while open the pane under the tray pane's header. */
function TrayPane({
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
			{open ? (
				<TrayContent className={trayBody}>
					<Pane
						stagePath={stagePath}
						at={TRAY}
						paneId={plane}
						planeId={plane}
						cellSpecs={cellSpecs}
						focused
						header={(menu) => <WindowHeader menu={menu} />}
					/>
				</TrayContent>
			) : null}
		</Tray>
	);
}

/** The tray pane's actions, its `...` and close, and the plane menu on a right-click on its header. */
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
