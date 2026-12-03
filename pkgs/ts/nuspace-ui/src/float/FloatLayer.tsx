// The floating windows over the desk area: planes opened beside whatever main
// shows, the third placement next to solo and desk.
//
// The kit's `FloatStack` draws them: one bar in the bottom right corner with
// an item per floated plane, and the windows laid out bottom, side or free,
// as the bar's menu picks. This layer only feeds it the float store
// (./store.ts) and takes its changes back. Each item shows the plane's title
// and icon off the space's tree, as the sidebar shows them.
//
// A float is a regular pane (../pane/Pane.tsx, `at` a float) only while its
// window is open: the same run, the same visit, the same menu as anywhere. A
// shut float is a chip in the bar and draws no pane, so its plane is not
// shown (../core/shown.ts). The kit keeps every window mounted; this layer
// mounts the pane only in an open one.
//
// The window has no pane header: in bottom the open bar item is its header,
// in side and free the kit's slim one. Its more menu holds the two ways out,
// "Open to the side" (into the current desk, or a new desk of two on a solo
// plane) and "Open full" (the plane solo), both closing the float first, then
// the pane menu's plane items.
//
// A plane main shows locks its float (`useLockedFloats`): shut, dimmed, "Open
// in main" on its item, until main lets it go. A plane the space no longer
// has leaves the floats.
//
// In side, the panel's width goes up to the shell (`onInset`), which pads
// main's scrollers by it: the panel floats over main, main's layout stays.
//
// Mounted by the shell (../shell/Shell.tsx) in the desk area's panel, beside
// `<main>` and outside the route, so it stays put across solo, desks and
// every navigation.

import type { Path } from "@nustackdev/ui-core";
import {
	DropdownMenuItem,
	DropdownMenuSeparator,
	Float,
	FloatActions,
	FloatClose,
	FloatContent,
	FloatHeader,
	FloatMenu,
	FloatStack,
	IconMark,
	pathKey,
} from "@nustackdev/ui-kit";
import { Maximize2, PanelRight } from "lucide-react";
import { useMemo } from "react";
import { useCellSpecs } from "../core/viewer";
import { floatBody } from "../design";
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
import { OPEN_IN_MAIN, openFloatPlanes } from "./model";
import {
	closeFloatPlane,
	floatLink,
	floatToFull,
	setFloatState,
	useDropMissingFloats,
	useLockedFloats,
} from "./store";

const FLOAT: PaneAt = { kind: "float" };

/** Move the float of `plane` into main to the side of the focused pane. */
export function floatToTheSide(plane: string): void {
	const link = floatLink(plane);
	closeFloatPlane(plane);
	openToTheSide(link);
}

export function FloatLayer({
	viewerPath,
	sidebarPath,
	inert,
	onInset,
}: {
	viewerPath: Path;
	/** The SidebarRef node: the space's tree, for the items' looks and planes gone. */
	sidebarPath: Path | null;
	inert?: boolean;
	/** The side panel's width while it is open over main, else 0. */
	onInset?: (inset: number) => void;
}) {
	const { floats, locked } = useLockedFloats();
	useDropMissingFloats(sidebarPath);
	const tree = usePlaneTree(sidebarPath);
	const cellSpecs = useCellSpecs(viewerPath);
	const open = new Set(openFloatPlanes(floats, locked, false));

	return (
		<FloatStack
			state={floats}
			onStateChange={setFloatState}
			onSideInsetChange={onInset}
			inert={inert}
		>
			{floats.order.map((plane) => (
				<FloatedPane
					key={plane}
					viewerPath={viewerPath}
					plane={plane}
					row={tree[plane]}
					open={open.has(plane)}
					locked={locked.has(plane)}
					cellSpecs={cellSpecs}
				/>
			))}
		</FloatStack>
	);
}

/** One float: its item off the tree, and while open the pane under the window's header. */
function FloatedPane({
	viewerPath,
	plane,
	row,
	open,
	locked,
	cellSpecs,
}: {
	viewerPath: Path;
	plane: string;
	row: TreeRow | undefined;
	open: boolean;
	locked: boolean;
	cellSpecs: CellSpec[];
}) {
	const viewerKey = pathKey(viewerPath);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const path = useMemo(() => panePath(viewerPath, plane), [viewerKey, plane]);
	const head = usePaneHead(path);
	const title = row?.title || head?.title || TITLE_FALLBACK;
	const glyph = row?.icon || head?.meta.icon;
	const icon = useMemo(() => <IconMark icon={planeIcon(glyph)} />, [glyph]);

	return (
		<Float id={plane} title={title} icon={icon} locked={locked ? OPEN_IN_MAIN : undefined}>
			{open ? (
				<FloatContent className={floatBody}>
					<Pane
						viewerPath={viewerPath}
						at={FLOAT}
						planeId={plane}
						cellSpecs={cellSpecs}
						focused
						header={(menu) => <WindowHeader plane={plane} menu={menu} />}
					/>
				</FloatContent>
			) : null}
		</Float>
	);
}

/** The window's actions: its more menu (the ways out, then the plane's items) and close. */
function WindowHeader({ plane, menu }: { plane: string; menu: PaneMenuProps }) {
	return (
		<FloatHeader>
			<FloatActions>
				<FloatMenu contentClassName={planeMenu}>
					<DropdownMenuItem onSelect={() => floatToTheSide(plane)}>
						<PanelRight />
						Open to the side
					</DropdownMenuItem>
					<DropdownMenuItem onSelect={() => floatToFull(plane)}>
						<Maximize2 />
						Open full
					</DropdownMenuItem>
					{menu.meta ? (
						<>
							<DropdownMenuSeparator />
							<PaneMenuItems parts={dropdownParts} {...menu} />
						</>
					) : null}
				</FloatMenu>
				<FloatClose />
			</FloatActions>
		</FloatHeader>
	);
}
