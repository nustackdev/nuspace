// A desk on the stage: one item of it at a time, under its header
// (./DeskHeader.tsx).
//
//   a Cell alone   its Viewer, over all of the stage
//   a strip        one row of columns left to right (./Column.tsx), each the
//                  stage's full height with its panes on top of each other.
//                  The row scrolls sideways only
//   nothing        an empty desk: a hint to drag a page in
//
// All of it but the header takes what is dropped on it (../stage/DropRegion.tsx).
//
// Which pane has the focus, and how far it is scrolled, is of this window and
// never on the desk. The focus moves on a press in a pane, and the pane that
// gets it is brought into view, sideways only as far as needed: after a press
// only once that is a click, as nothing may move under the pointer before.

import { EmptyState, ScrollArea } from "@nustackdev/ui-kit";
import { Columns2 } from "lucide-react";
import { type ReactNode, useEffect, useRef } from "react";
import { changeDesk } from "../core/desks";
import { focusPane, linksOf, type Route } from "../core/router";
import {
	deskColumns,
	deskEmpty,
	deskFrame,
	deskRow,
	deskRowViewport,
	deskStripArea,
	stageFill,
} from "../design";
import { dragSource } from "../drag/payload";
import { DropRegion } from "../stage/DropRegion";
import { viewerOf } from "../viewer/reveal";
import { Viewer } from "../viewer/Viewer";
import { Column } from "./Column";
import { DeskHeader } from "./DeskHeader";
import * as M from "./model";

type DeskRoute = Extract<Route, { kind: "desk" | "item" }>;

export function Desk({ route }: { route: DeskRoute }) {
	return (
		<div className={deskFrame}>
			<DeskHeader desk={route.desk} />
			<DropRegion shown={route}>
				{route.kind === "desk" ? <EmptyDesk /> : <OneItem route={route} />}
			</DropRegion>
		</div>
	);
}

function EmptyDesk() {
	return (
		<EmptyState
			className={deskEmpty}
			icon={<Columns2 />}
			description="Drag a page here from the sidebar"
		>
			This desk is empty
		</EmptyState>
	);
}

function OneItem({ route }: { route: Extract<Route, { kind: "item" }> }) {
	const { desk, item, focus } = route;
	const row = useRef<HTMLDivElement | null>(null);
	/** The Cell of the pane that got the focus by a press. */
	const pressed = useRef("");
	const show = (cell: string) => {
		if (row.current)
			viewerOf(cell, row.current)?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
	};

	// Also when another pane comes beside it, or it moves.
	const cells = linksOf(route)
		.map((link) => link.cell)
		.join();
	// biome-ignore lint/correctness/useExhaustiveDependencies: again when the panes are others.
	useEffect(() => {
		if (pressed.current !== focus) show(focus);
		pressed.current = "";
	}, [focus, item.id, cells]);

	const viewer = (cell: string): ReactNode => (
		<Viewer
			key={cell}
			cell={cell}
			header
			drag={dragSource(() =>
				item.kind === "strip"
					? { kind: "pane", desk, item: item.id, cell }
					: { kind: "item", desk, item: item.id },
			)}
			onClose={() =>
				changeDesk(desk, (d) =>
					item.kind === "strip" ? M.closePane(d, item.id, cell) : M.closeItem(d, item.id),
				)
			}
		/>
	);

	if (item.kind === "cell") return <div className={stageFill}>{viewer(focus)}</div>;
	return (
		<div className={deskStripArea}>
			<ScrollArea
				orientation="horizontal"
				className={deskRow}
				viewportClassName={deskRowViewport}
				viewportRef={row}
			>
				<div className={deskColumns}>
					{item.columns.map((column, i) => (
						<Column
							key={M.shown(column.panes[0]).cell}
							desk={desk}
							item={item.id}
							column={column}
							only={item.columns.length === 1}
							last={i === item.columns.length - 1}
							focus={focus}
							viewer={viewer}
							onPress={(cell) => {
								if (cell === focus) return;
								pressed.current = cell;
								focusPane(desk, item.id, cell);
							}}
							onClick={show}
						/>
					))}
				</div>
			</ScrollArea>
		</div>
	);
}
