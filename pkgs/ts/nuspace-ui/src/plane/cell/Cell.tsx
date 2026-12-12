// One cell on a plane: its row, its controls, and the program inside. The row
// is a plane grid row (see ../../design/document.ts): the cell's box in the
// content track, its grip in the left gutter, and its + in the right gutter
// (./Gutter.tsx).
//
// There is no cell kind to branch on. A loaded cell (one the plane's prog
// drives in this pane) renders the subtree at its own address -- the ui
// refs its program mounted, which arrive as ordinary nodes -- through
// `NodeView`, inside the same `docCell`, with the same controls: drag with
// the cell's menu, add below, and the source. A cell not loaded is a bare
// row by name, with the same grip and menu: nothing is shown on its behalf.
// Its name waits `VIEW_LOADER_DELAY_MS` as a view does, so a plane opening,
// whose cells load as its run comes up, never flashes their names.
// See ./address.ts for where that address is.
//
// `editable` is the plane's setting. Off, the cell is read-only: its menu
// cannot delete, there is nothing to add or drag, and the source opens in a
// read-only editor that never saves.
//
// The controls are always mounted. Whether they show is the row's own CSS
// (`docGutterLane`): `data-selected` marks it as the one selected
// cell.
//
// Nothing here knows what the cell draws. A press inside it is reported
// (`onPress`) and the plane decides what a drag from there means; the keys
// of what it draws are that editor's own, and its document reports what it
// had no use for through the kit registry, never through this row. Where
// the caret is, it does say (`onCaret`): in what the cell draws, elsewhere
// in its row, or gone from it. That is the row's own focus, nothing read
// out of the editor.

import type { Path } from "@nustackdev/ui-core";
import { Badge } from "@nustackdev/ui-kit";
import type * as React from "react";
import {
	docCell,
	docCellRow,
	docDropBelow,
	docDropIndicator,
	docDropSide,
	docDropSideHint,
} from "../../design";
import { LAYOUT_ROW, type Mark } from "../layout/drag";
import type { FocusReq } from "../state";
import type { CellSpec, Cell as CellValue, ExitDir } from "../types";
import { LeftGutter, type MoveTo, RightGutter } from "./Gutter";
import { BareName, ProgramCell } from "./Program";

export function Cell({
	cell,
	spec,
	uiPath,
	editable,
	hidden,
	selected,
	selectedStrong,
	editing,
	focusReq,
	dragging,
	drop,
	alone,
	setEl,
	onPointerIn,
	onSetEditing,
	onDrag,
	onPlus,
	onPlusAbove,
	onDelete,
	onRestart,
	onTransfer,
	moveTo,
	onPress,
	onSelect,
	onFocusConsumed,
	onDrawn,
	onCommit,
	onExit,
	onCaret,
}: {
	cell: CellValue;
	/** The installed spec it was made from, for its menu's label and icon. */
	spec?: CellSpec;
	/** Where this cell's own refs live in the tree. */
	uiPath: Path;
	editable: boolean;
	/** Drawn but not shown: an input line stands in for it, or it is leaving (../state.ts). */
	hidden?: boolean;
	selected: boolean;
	/** Part of a multi-cell selection. */
	selectedStrong: boolean;
	/** Source open. */
	editing: boolean;
	focusReq: FocusReq | null;
	dragging: boolean;
	/** Where a drag would drop on this cell: above, under, or beside it (../layout/drag.ts). */
	drop?: Mark | null;
	/** It is alone on its row: the row a drag reads, named by this cell. */
	alone?: boolean;
	setEl: (el: HTMLElement | null) => void;
	/** A plain primary-button press landed inside the cell. */
	onPointerIn: () => void;
	onSetEditing: (on: boolean) => void;
	onDrag: (e: React.PointerEvent, onClick: () => void) => void;
	/** Open a line below this cell. Not a cell: see ../Ghost.tsx. */
	onPlus: () => void;
	/** Open a line above it, where the plane can put one (its menu's "Insert above"). */
	onPlusAbove?: () => void;
	onDelete: () => void;
	/** Run the cell again. */
	onRestart: () => void;
	/** Open the plane picker for this cell. */
	onTransfer: () => void;
	/** Its menu's "Move to": the area it is in, and a move to another. Left out, none. */
	moveTo?: MoveTo;
	/** A press anywhere in the row: the plane may start a range select from it. */
	onPress?: (e: React.PointerEvent) => void;
	onSelect: () => void;
	onFocusConsumed: () => void;
	/** What the program draws has mounted. */
	onDrawn?: () => void;
	onCommit: (source: string) => void;
	onExit: (dir: ExitDir, column: number | undefined) => void;
	/**
	 * The caret arrived in what the cell draws ("ui") or elsewhere in its
	 * row, or left it (null); `nowhere` when it left for no other element.
	 */
	onCaret?: (where: "ui" | "row" | null, nowhere?: boolean) => void;
}) {
	return (
		// biome-ignore lint/a11y/noStaticElementInteractions: a mousedown anywhere in a cell hands control to that cell's own editor
		<div
			ref={setEl}
			data-cell={cell.id}
			{...(alone ? { [LAYOUT_ROW]: cell.id } : {})}
			hidden={hidden}
			data-selected={selected && !selectedStrong ? "" : undefined}
			className={docCellRow({ dragging })}
			onPointerDown={onPress}
			onMouseDown={(e) => {
				// A plain click inside a cell leaves cell-selection mode;
				// the cell's own editor takes over from here.
				if (e.button === 0) onPointerIn();
			}}
			onFocus={(e) => onCaret?.((e.target as Element).closest?.("[data-cell-ui]") ? "ui" : "row")}
			onBlur={(e) => {
				// Within the row, the focus that follows says where it went.
				// Nowhere at all (the window lost focus, or the row is being
				// removed and the browser says so first) is told apart.
				const to = e.relatedTarget as Node | null;
				if (!e.currentTarget.contains(to)) onCaret?.(null, to === null);
			}}
		>
			<LeftGutter
				editable={editable}
				cell={cell}
				spec={spec}
				editing={editing}
				onSetEditing={onSetEditing}
				onDrag={onDrag}
				onPlus={onPlus}
				onPlusAbove={onPlusAbove}
				onDelete={onDelete}
				onRestart={onRestart}
				onTransfer={onTransfer}
				moveTo={moveTo}
				onSelect={onSelect}
			/>
			<div className={docCell({ selected })} data-cell-body="">
				{drop?.kind === "above" ? <span className={`${docDropIndicator} top-0`} /> : null}
				{drop?.kind === "below" ? <span className={docDropBelow} /> : null}
				{drop?.kind === "left" || drop?.kind === "right" ? (
					<>
						<span className={docDropSide(drop.kind)} />
						<Badge className={docDropSideHint(drop.kind)}>{drop.hint}</Badge>
					</>
				) : null}
				{cell.loaded ? (
					<ProgramCell
						source={cell.source}
						draws={cell.draws}
						uiPath={uiPath}
						status={cell.status}
						editing={editing}
						focusReq={focusReq}
						onFocusConsumed={onFocusConsumed}
						onDrawn={onDrawn}
						onCommit={onCommit}
						onExit={onExit}
						onSelectSelf={onSelect}
						onSetEditing={onSetEditing}
						readOnly={!editable}
					/>
				) : (
					<BareName name={cell.name} />
				)}
			</div>
			{editable ? <RightGutter onPlus={onPlus} /> : null}
		</div>
	);
}
