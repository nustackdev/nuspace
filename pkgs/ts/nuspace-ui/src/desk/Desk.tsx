// A desk on the stage: one item of it at a time, under its header
// (./DeskHeader.tsx).
//
//   a Cell alone   its Viewer, over all of the stage
//   a strip        one row of columns left to right (./Column.tsx), each the
//                  stage's full height with its panes on top of each other.
//                  The row scrolls sideways only
//   nothing        an empty desk: a hint to drag a page in
//
// Which pane has the focus, and how far it is scrolled, is of this window and
// never on the desk. The focus moves on a press in a pane, and the pane that
// gets it is brought into view, sideways only as far as needed.

import { EmptyState, ScrollArea } from "@nustackdev/ui-kit";
import { Columns2 } from "lucide-react";
import { type ReactNode, useEffect, useRef } from "react";
import { changeDesk } from "../core/desks";
import { linksOf, type Route } from "../core/router";
import {
	deskColumns,
	deskEmpty,
	deskFrame,
	deskRow,
	deskRowViewport,
	deskStripArea,
	stageArea,
	stageOne,
} from "../design";
import { viewerOf } from "../viewer/reveal";
import { Viewer } from "../viewer/Viewer";
import { Column } from "./Column";
import { DeskHeader } from "./DeskHeader";
import * as M from "./model";

export type DeskRoute = Extract<Route, { kind: "desk" | "item" }>;

export function Desk({ route }: { route: DeskRoute }) {
	return (
		<div className={deskFrame}>
			<DeskHeader desk={route.desk} />
			{route.kind === "desk" ? <EmptyDesk /> : <OneItem route={route} />}
		</div>
	);
}

function EmptyDesk() {
	return (
		<div className={stageArea}>
			<EmptyState
				className={deskEmpty}
				icon={<Columns2 />}
				description="Drag a page here from the sidebar"
			>
				This desk is empty
			</EmptyState>
		</div>
	);
}

function OneItem({ route }: { route: Extract<Route, { kind: "item" }> }) {
	const { desk, item, focus } = route;
	const row = useRef<HTMLDivElement | null>(null);

	// Also when another pane comes beside it, or it moves.
	const cells = linksOf(route)
		.map((link) => link.cell)
		.join();
	// biome-ignore lint/correctness/useExhaustiveDependencies: again when the panes are others.
	useEffect(() => {
		if (row.current)
			viewerOf(focus, row.current)?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
	}, [focus, item.id, cells]);

	const viewer = (cell: string): ReactNode => (
		<Viewer
			key={cell}
			cell={cell}
			header
			onClose={() =>
				changeDesk(desk, (d) =>
					item.kind === "strip" ? M.closePane(d, item.id, cell) : M.closeItem(d, item.id),
				)
			}
		/>
	);

	if (item.kind === "cell")
		return (
			<div className={stageArea}>
				<div className={stageOne}>{viewer(focus)}</div>
			</div>
		);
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
						/>
					))}
				</div>
			</ScrollArea>
		</div>
	);
}
