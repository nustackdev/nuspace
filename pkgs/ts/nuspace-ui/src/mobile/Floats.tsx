// The phone's floating windows: the same floats as desktop's
// (../float/store.ts, kept per device), drawn the touch way.
//
// The kit's `FloatStack` on touch is a bottom sheet with the tab bar for its
// header; minimized it is the mini player, the handle and the header on the
// dock's top edge. It sits in the AppFrame's overlay (./Shell.tsx), so the
// frame is its box. Each float holds the plane screen (./plane/MobilePlane.tsx)
// without its own header: the sheet's header names it. The more menu has one
// way out, "Open full" (the plane on the screen, the float closed first).
//
// While minimized the screen pads its bottom by the mini player's height
// (`useFloatBar`, read by ./Viewer.tsx), so nothing hides behind it.
//
// The rules are desktop's (../float/FloatLayer.tsx). A float shows its plane
// only while it is the sheet's front, minimized or not (the mini player
// keeps it running); the ones behind are tabs and draw nothing. A plane the
// screen shows locks its tab: dimmed, never brought forward, until the screen
// lets it go. A plane the space no longer has leaves the floats.

import type { Path } from "@nustackdev/ui-core";
import {
	DropdownMenuItem,
	Float,
	FloatActions,
	FloatClose,
	FloatContent,
	FloatHeader,
	FloatMenu,
	FloatMinimize,
	FloatStack,
	IconMark,
	pathKey,
} from "@nustackdev/ui-kit";
import { Maximize2 } from "lucide-react";
import { useMemo } from "react";
import { useTypePath } from "../core/surfaces";
import { useCellSpecs } from "../core/viewer";
import { mobileFloatBody } from "../design";
import { planeMenu } from "../design/menu";
import { OPEN_IN_MAIN, openFloatPlanes } from "../float/model";
import {
	floatToFull,
	setFloatState,
	useDropMissingFloats,
	useFloats,
	useLockedFloats,
} from "../float/store";
import { planeIcon } from "../icon/parse";
import { panePath, usePaneHead } from "../pane/state";
import { TITLE_FALLBACK } from "../pane/titles";
import type { CellSpec } from "../plane/types";
import { usePlaneTree } from "../sidebar/state";
import type { TreeRow } from "../sidebar/types";
import { MobilePlane } from "./plane/MobilePlane";

/** Whether the mini player shows: floats open and minimized. */
export function useFloatBar(): boolean {
	const floats = useFloats();
	return floats.minimized && floats.order.length > 0;
}

export function MobileFloats({ viewerPath }: { viewerPath: Path }) {
	const { floats, locked } = useLockedFloats();
	const sidebar = useTypePath("SidebarRef");
	useDropMissingFloats(sidebar);
	const tree = usePlaneTree(sidebar);
	const cellSpecs = useCellSpecs(viewerPath);
	const open = new Set(openFloatPlanes(floats, locked, true));

	return (
		<FloatStack state={floats} onStateChange={setFloatState}>
			{floats.order.map((plane) => (
				<FloatedPlane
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

/** One float: its tab off the space's tree, and while open the plane. */
function FloatedPlane({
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
			<FloatHeader>
				<FloatActions>
					<FloatMenu contentClassName={planeMenu}>
						<DropdownMenuItem onSelect={() => floatToFull(plane)}>
							<Maximize2 />
							Open full
						</DropdownMenuItem>
					</FloatMenu>
					<FloatMinimize />
					<FloatClose />
				</FloatActions>
			</FloatHeader>
			{open ? (
				<FloatContent className={mobileFloatBody}>
					<MobilePlane
						viewerPath={viewerPath}
						planeId={plane}
						cellSpecs={cellSpecs}
						active={false}
						titled={false}
						floated
					/>
				</FloatContent>
			) : null}
		</Float>
	);
}
