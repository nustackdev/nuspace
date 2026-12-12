// One cell on the phone: what its program draws, and nothing else. No
// gutter, no grip, no source editor: the source opens read-only from the
// cell's options sheet (./CellSheet.tsx).
//
// The inside follows desktop's (../../plane/cell/Program.tsx) minus the
// editor: the view once it lands, a skeleton if it is slow, a "No view" chip
// for a cell that draws nothing. The cell shows its own error through its
// view; its status is in its options sheet. No tooltip on the chip: a phone
// has no hover. A cell the plane's prog does not drive here is a bare row by
// name.
//
// Browsing, a cell takes no gesture of its own: a touch is its content's, and
// a long-press is the phone's (select, copy, look up). Editing cells
// (./editing.ts), its content is inert and the whole cell is one button that
// opens its options, its outline saying so.

import type { Path } from "@nustackdev/ui-core";
import { Badge, NodeView, Skeleton, Text, useAfter } from "@nustackdev/ui-kit";
import type * as React from "react";
import { useRef } from "react";
import {
	docProgram,
	docProgramFields,
	docProgramHeadless,
	docProgramHeadlessChip,
	docProgramLoading,
	docProgramLoadingLine,
	docProgramLoadingLineShort,
	mobileCell,
} from "../../design";
import { useCellHasUi } from "../../plane/cell/address";
import { VIEW_LOADER_DELAY_MS } from "../../plane/cell/Program";
import { type Cell, isBad } from "../../plane/types";

export function MobileCell({
	cell,
	uiPath,
	pressed,
	editing,
	onOptions,
}: {
	cell: Cell;
	/** Where this cell's own refs live in the tree. */
	uiPath: Path;
	/** Its options sheet is open. */
	pressed: boolean;
	/** The plane's cells are being edited: a tap opens its options. */
	editing: boolean;
	onOptions: () => void;
}) {
	// One shape either way, so going in and out of editing never remounts
	// what the cell draws: only the outer props and the inner inert change.
	const button = editing
		? ({
				role: "button",
				tabIndex: 0,
				"aria-label": cell.name ? `Options for ${cell.name}` : "Cell options",
				"aria-haspopup": "dialog",
				onClick: onOptions,
				onKeyDown: (e: React.KeyboardEvent<HTMLDivElement>) => {
					if (e.key !== "Enter" && e.key !== " ") return;
					e.preventDefault();
					onOptions();
				},
			} as const)
		: {};
	return (
		<div
			data-cell={cell.id}
			data-editing={editing ? "" : undefined}
			className={mobileCell(pressed, editing)}
			{...button}
		>
			<div inert={editing}>
				<CellOutput cell={cell} uiPath={uiPath} />
			</div>
		</div>
	);
}

/** What the program produced: its view, or a note that it has none. A bare row for a cell not loaded. */
function CellOutput({ cell, uiPath }: { cell: Cell; uiPath: Path }) {
	const { status, draws } = cell;
	const hasUi = useCellHasUi(uiPath);
	// Once a view has shown, an empty cell cleared it: no waiting again.
	const drewOnce = useRef(false);
	if (hasUi) drewOnce.current = true;
	const waiting =
		cell.loaded && !hasUi && !drewOnce.current && !isBad(status.state) && draws !== false;
	const loader = useAfter(waiting, VIEW_LOADER_DELAY_MS);

	if (!cell.loaded) {
		return (
			<Text tone="muted" size="sm" className="truncate" data-cell-bare="">
				{cell.name}
			</Text>
		);
	}
	return (
		<div className={docProgram}>
			{hasUi ? (
				<div className={docProgramFields} data-cell-ui="">
					<NodeView path={uiPath} />
				</div>
			) : waiting ? (
				loader ? (
					<div className={docProgramLoading} aria-busy="true" data-view-loading="">
						<Skeleton shape="text" className={docProgramLoadingLine} />
						<Skeleton shape="text" className={docProgramLoadingLineShort} />
					</div>
				) : null
			) : (
				<div className={docProgramHeadless}>
					<Badge variant="dashed" size="sm" className={docProgramHeadlessChip}>
						No view
					</Badge>
				</div>
			)}
		</div>
	);
}
