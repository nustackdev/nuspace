// The tray: small windows over whatever the stage shows, each a Viewer of one
// Cell without a header of its own.
//
// The kit's `TrayStack` draws it: one bar in the bottom right corner with an
// item for each window, and the open windows at the bottom, at the side or
// free, as the menu of the bar says. This gives it the store (./store.ts) and
// takes its changes back. At the bottom the item of an open window is its
// header, else the window has the kit's slim one. It has the menu of the Cell
// (../menu/CellMenu.tsx), also on a right-click, and a close.
//
// The windows at the bottom and at the side keep to the stage, and what they
// cover of it goes up to the shell. Free ones go anywhere in the window, the
// sidebar too, and snap to the edges of the stage.
//
// Whatever drags one Cell (../drag/payload.ts) can drop here, and what that does
// is in the table of all drops (../desk/dnd.ts):
//
//   on the bar      "Open in tray": in a window of its own
//   on a window     "Replace": that window shows it in place
//
// One that can't come here is told why. The kit asks only once for all of the
// tray whether it takes a drag, so a drop that would change nothing is kept
// from it on the way there.
//
// A window drags out by its item in the bar, and at the side by its header.
// Along the bar it goes to another spot in it (./reorder.tsx).
//
// It is over the sidebar and the stage and outside of both, so it stays as it
// is while the stage moves on.

import {
	cn,
	Tray,
	TrayActions,
	TrayClose,
	TrayContent,
	TrayHeader,
	TrayMenu,
	TrayStack,
} from "@nustackdev/ui-kit";
import type * as React from "react";
import { useEffect, useMemo } from "react";
import { usePlace } from "../core/place";
import type { Look } from "../core/wire";
import {
	cellMenu,
	shellTray,
	trayDropMark,
	trayDropNone,
	trayDropRefused,
	trayDropSpot,
	trayWindow,
	trayWindowDrop,
} from "../design";
import { dropInTray, idleInTray, whyNotInTray } from "../desk/dnd";
import { dragging, dragKind, readDrag, useDragging } from "../drag/payload";
import { CellIcon } from "../icon/CellIcon";
import { CellContextItems, CellDropdownItems, type MenuOf, OPEN_IN_TRAY } from "../menu/CellMenu";
import { Viewer } from "../viewer/Viewer";
import { type Reorder, SpotLine, useReorder } from "./reorder";
import { closeTrayWindow, keepLook, openWindows, setTrayStack, useTrays } from "./store";

/** What a drop on a window says. */
export const REPLACE = "Replace";

/** What a drop of a window says that moves it in the bar. */
export const MOVE_HERE = "Move here";

export function TrayLayer({
	stage,
	inert,
	onInset,
	onBottomInset,
}: {
	/** The box of the stage. */
	stage: HTMLElement | null;
	inert: boolean;
	/** How much of the stage the window at the side covers, from the right, else 0. */
	onInset: (px: number) => void;
	/** How much of it the windows at the bottom cover, from the bottom, else 0. */
	onBottomInset: (px: number) => void;
}) {
	const trays = useTrays();
	const open = new Set(openWindows(trays));
	const reorder = useReorder();
	const { moving, spot } = reorder;
	const dragged = useDragging();
	const refused = whyNotInTray(dragged);
	const bounds = useMemo(() => ({ docked: stage ?? ("parent" as const) }), [stage]);
	const snapTo = useMemo(() => (stage ? [stage] : []), [stage]);
	// Of a window that goes along the bar only the label, as the line shows where.
	const along = spot ? trayDropSpot : trayDropNone;
	const mark = refused ? trayDropRefused : moving ? along : trayDropMark;

	return (
		<>
			<TrayStack
				label="Tray"
				state={trays}
				onStateChange={setTrayStack}
				bounds={bounds}
				snapTo={snapTo}
				onSideInsetChange={onInset}
				onBottomInsetChange={onBottomInset}
				className={shellTray}
				inert={inert}
				drop={{
					accepts: (types) => dragKind(types) !== null,
					onDrop: (data, { tray }) => {
						const payload = readDrag(data);
						if (tray === null && reorder.drop()) return;
						if (payload) dropInTray(payload, tray);
					},
					windows: true,
					effect: refused ? "none" : "move",
					label: refused ?? (spot ? MOVE_HERE : OPEN_IN_TRAY),
					windowLabel: refused ?? REPLACE,
					markClassName: mark,
				}}
				onDragOverCapture={(e: React.DragEvent) => {
					const at = e.target as Element;
					const on = at.closest("[data-tray-id]")?.getAttribute("data-tray-id") ?? null;
					const bar = at.closest("[data-slot=tray-bar]");
					if (reorder.aim(e, bar)) return;
					if ((moving && bar) || idleInTray(dragging(), on)) e.stopPropagation();
				}}
				onDragLeaveCapture={(e: React.DragEvent) => {
					if (!e.currentTarget.contains(e.relatedTarget as Node | null)) reorder.aim(e, null);
				}}
			>
				{trays.order.map((cell) => (
					<TrayWindow
						key={cell}
						cell={cell}
						last={trays.looks[cell]}
						open={open.has(cell)}
						dropping={dragged !== null}
						reorder={reorder}
					/>
				))}
			</TrayStack>
			{spot ? <SpotLine spot={spot} /> : null}
		</>
	);
}

function TrayWindow({
	cell,
	last,
	open,
	dropping,
	reorder,
}: {
	cell: string;
	/** How it looked last, for as long as nothing else says it. */
	last: Look | undefined;
	open: boolean;
	/** Whether a Cell is being dragged, which may drop on it. */
	dropping: boolean;
	reorder: Reorder;
}) {
	const { name, icon, kind, spec, missing } = usePlace(cell);
	useEffect(() => {
		if (name) keepLook(cell, { name, icon, kind, spec });
	}, [cell, name, icon, kind, spec]);
	const look = useMemo(
		() => (name || !last ? { name, icon, kind, spec } : last),
		[name, icon, kind, spec, last],
	);
	const glyph = useMemo(() => <CellIcon look={look} id={cell} />, [look, cell]);
	const { dragOf } = reorder;
	const drag = useMemo(() => dragOf(cell), [dragOf, cell]);
	const of: MenuOf = { cell, page: look.kind === "page", inViewer: true };

	return (
		<Tray id={cell} title={look.name || "Untitled"} icon={glyph} drag={drag}>
			{open ? (
				<TrayContent className={cn(trayWindow, dropping && trayWindowDrop)}>
					<TrayHeader
						menu={missing ? undefined : <CellContextItems {...of} />}
						menuClassName={cellMenu}
					>
						<TrayActions>
							{missing ? null : (
								<TrayMenu contentClassName={cellMenu}>
									<CellDropdownItems {...of} />
								</TrayMenu>
							)}
							<TrayClose />
						</TrayActions>
					</TrayHeader>
					<Viewer key={cell} cell={cell} onClose={() => closeTrayWindow(cell)} />
				</TrayContent>
			) : null}
		</Tray>
	);
}
