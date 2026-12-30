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
// It is over the sidebar and the stage and outside of both, so it stays as it
// is while the stage moves on.

import {
	Tray,
	TrayActions,
	TrayClose,
	TrayContent,
	TrayHeader,
	TrayMenu,
	TrayStack,
} from "@nustackdev/ui-kit";
import { useEffect, useMemo } from "react";
import { usePlace } from "../core/place";
import type { Look } from "../core/wire";
import { cellMenu, shellTray, trayWindow } from "../design";
import { CellIcon } from "../icon/CellIcon";
import { CellContextItems, CellDropdownItems, type MenuOf } from "../menu/CellMenu";
import { Viewer } from "../viewer/Viewer";
import { closeTrayWindow, keepLook, openWindows, setTrayStack, useTrays } from "./store";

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
	const bounds = useMemo(() => ({ docked: stage ?? ("parent" as const) }), [stage]);
	const snapTo = useMemo(() => (stage ? [stage] : []), [stage]);

	return (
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
		>
			{trays.order.map((cell) => (
				<TrayWindow key={cell} cell={cell} last={trays.looks[cell]} open={open.has(cell)} />
			))}
		</TrayStack>
	);
}

function TrayWindow({
	cell,
	last,
	open,
}: {
	cell: string;
	/** How it looked last, for as long as nothing else says it. */
	last: Look | undefined;
	open: boolean;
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
	const of: MenuOf = { cell, page: look.kind === "page" };

	return (
		<Tray id={cell} title={look.name || "Untitled"} icon={glyph}>
			{open ? (
				<TrayContent className={trayWindow}>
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
