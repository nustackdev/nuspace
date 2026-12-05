// Desk: a saved arrangement of panes on the stage, one item at a time. The
// orchestrator for a desk url (../core/router.ts):
//
//   item   a plane item: its plane alone, full size, like solo. A strip:
//          one row of columns left to right (./Column.tsx), each the
//          stage's full height with its panes stacked in it. The row
//          scrolls sideways only, in the kit's scroll area
//   desk   an empty desk: a hint to drag a plane in
//
// The desk header runs across the top, over what it shows (./DeskHeader.tsx):
// the desk's name and close, nothing else.
//
// Drops (../stage/drop.tsx) land on a pane's edge or half, or anywhere on an
// empty desk; the stage hands this the handlers and the aim.

import { Badge, EmptyState, ScrollArea } from "@nustackdev/ui-kit";
import { Columns2 } from "lucide-react";
import { type ReactNode, type RefObject, useRef } from "react";
import { useDesks } from "../core/desks";
import type { Route } from "../core/router";
import {
	deskColumns,
	deskEmpty,
	deskEmptyAim,
	deskFrame,
	deskRow,
	deskRowViewport,
	deskStripArea,
	stageArea,
	stageOne,
} from "../design";
import { DropRegion } from "../stage/DropRegion";
import type { StageDrop } from "../stage/drop";
import { Column } from "./Column";
import { DeskHeader } from "./DeskHeader";
import { dragging, dropDoes } from "./dnd";
import { shown } from "./model";

/** What an empty desk says, and the hint under it. */
export const EMPTY_DESK = "This desk is empty";
export const EMPTY_DESK_HINT = "Drag a plane here from the sidebar";

export function Desk({
	route,
	pane,
	drop,
	areaRef,
}: {
	/** The route on a desk: an empty desk or one of its items. */
	route: Extract<Route, { kind: "desk" } | { kind: "item" }>;
	/** The pane showing a plane, as the stage draws one. */
	pane: (plane: string) => ReactNode;
	drop: StageDrop;
	/** The strip's scroll viewport: the stage brings the focused pane into it. */
	areaRef: RefObject<HTMLDivElement | null>;
}) {
	const desks = useDesks();
	// What the drop region measures against: the strip's columns, or the plane item's box.
	const host = useRef<HTMLDivElement | null>(null);

	// The header across the top, over what the desk shows.
	const framed = (deskId: string, body: ReactNode): ReactNode => (
		<div className={deskFrame}>
			<DeskHeader deskId={deskId} desk={desks?.[deskId] ?? null} />
			{body}
		</div>
	);
	if (route.kind === "desk") {
		return framed(
			route.desk,
			<div className={stageArea} data-desk={route.desk} {...drop.props}>
				<EmptyState className={deskEmpty} icon={<Columns2 />} description={EMPTY_DESK_HINT}>
					{EMPTY_DESK}
				</EmptyState>
				{drop.aim?.kind === "end" ? (
					<span aria-hidden data-drop-region="" className={deskEmptyAim}>
						<Badge>{dropDoes(dragging(), drop.aim).label}</Badge>
					</span>
				) : null}
			</div>,
		);
	}
	if (route.item.kind === "plane") {
		const plane = shown(route.item).plane;
		return framed(
			route.desk,
			<div className={stageArea}>
				<div
					ref={host}
					className={stageOne}
					data-desk={route.desk}
					data-item={route.item.id}
					{...drop.props}
				>
					{pane(plane)}
					<DropRegion aim={drop.aim} refused={drop.refused} host={host} />
				</div>
			</div>,
		);
	}

	const { desk } = route;
	const item = route.item.id;
	const columns = route.item.columns;
	return framed(
		desk,
		<div className={deskStripArea}>
			<ScrollArea
				orientation="horizontal"
				className={deskRow}
				viewportClassName={deskRowViewport}
				viewportRef={areaRef}
				data-desk={desk}
				data-item={item}
				{...drop.props}
			>
				<div ref={host} className={deskColumns}>
					{columns.map((column, i) => (
						<Column
							key={column.panes[0] ? shown(column.panes[0]).plane : i}
							desk={desk}
							item={item}
							column={column}
							only={columns.length === 1}
							last={i === columns.length - 1}
							pane={pane}
						/>
					))}
					<DropRegion aim={drop.aim} refused={drop.refused} host={host} />
				</div>
			</ScrollArea>
		</div>,
	);
}
