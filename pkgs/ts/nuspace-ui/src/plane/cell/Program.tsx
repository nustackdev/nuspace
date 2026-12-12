// A loaded cell's interior: what its program draws, and its source when open.
//
// Per cell, never per plane. v0 had one code/display toggle for the whole
// document, which meant editing anything restarted everything. Here each
// cell flips independently, its neighbours keep running, and a save restarts
// exactly one cell. That is most of the DX win in this task.
//
// The cell decides what it displays: its view, its own error, drawn by its
// run through the tab session. Nothing here speaks for it. Its status shows
// in its info (./InfoBlock.tsx) and nowhere else, and its source only when
// the user opens the editor, never as a fallback.
//
// Two small sugars stay, read off the cell's row. A cell that draws nothing
// keeps one quiet line, a "No view" chip, so it is never an invisible gap.
// A cell whose view has not arrived yet is not the same as one that draws
// nothing: one whose row says it draws (`"ui"` among its fabrics, or an
// older cell that never said) waits, nothing for `VIEW_LOADER_DELAY_MS` so a
// quick view never flashes a placeholder, then a skeleton until the view
// lands. One that failed (it draws nothing more; its error is in its info),
// or drew and then cleared its view, gets the chip; the wait happens once.

import type { Path } from "@nustackdev/ui-core";
import {
	Badge,
	NodeView,
	Skeleton,
	Text,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
	useAfter,
} from "@nustackdev/ui-kit";
import { useCallback, useEffect, useRef } from "react";
import {
	docProgram,
	docProgramFields,
	docProgramHeadless,
	docProgramHeadlessChip,
	docProgramLoading,
	docProgramLoadingLine,
	docProgramLoadingLineShort,
} from "../../design";
import type { FocusReq } from "../state";
import { type CellStatus, type ExitDir, isBad } from "../types";
import { useCellHasUi } from "./address";
import { SourceEditor } from "./Code";

/** How long a cell that draws may wait for its view before a skeleton shows. */
export const VIEW_LOADER_DELAY_MS = 1000;

export type ProgramProps = {
	source: string;
	/** Whether the program draws, off its row's fabrics. Null: it never said. */
	draws: boolean | null;
	/** Where this cell's own refs live in the tree. See ./address.ts. */
	uiPath: Path;
	/** A failed cell is not waited for: it draws nothing more. */
	status: CellStatus | null;
	editing: boolean;
	focusReq: FocusReq | null;
	onFocusConsumed: () => void;
	/**
	 * What the program draws has mounted. Heard after everything inside it
	 * mounted in the same commit, so a document drawn there has registered.
	 */
	onDrawn?: () => void;
	onCommit: (source: string) => void;
	onExit: (dir: ExitDir, column: number | undefined) => void;
	onSelectSelf: () => void;
	onSetEditing: (on: boolean) => void;
	/** The plane is read-only: an open source shows but never saves. */
	readOnly?: boolean;
};

export function ProgramCell(props: ProgramProps) {
	const {
		source,
		draws,
		uiPath,
		status,
		editing,
		focusReq,
		onFocusConsumed,
		onDrawn,
		onCommit,
		onExit,
		onSelectSelf,
		onSetEditing,
		readOnly = false,
	} = props;

	const hasUi = useCellHasUi(uiPath);
	const dead = status ? isBad(status.state) : false;
	// Once a view has shown, an empty cell cleared it: no waiting again.
	const drewOnce = useRef(false);
	if (hasUi) drewOnce.current = true;
	// No view mounted, nothing else in its place, and one may still come.
	const waiting = !hasUi && !drewOnce.current && !editing && !dead && draws !== false;
	const loader = useAfter(waiting, VIEW_LOADER_DELAY_MS);

	// Once, when the view arrives: the callback changes every render.
	const drawn = useRef(onDrawn);
	drawn.current = onDrawn;
	useEffect(() => {
		if (hasUi) drawn.current?.();
	}, [hasUi]);

	// Unsaved edits keep the editor open: closing it would drop them.
	const leaveEditor = useCallback(
		(unsaved: boolean) => {
			if (!unsaved) onSetEditing(false);
			onSelectSelf();
		},
		[onSelectSelf, onSetEditing],
	);

	return (
		<div className={docProgram}>
			{editing ? (
				<SourceEditor
					source={source}
					focusReq={focusReq}
					onFocusConsumed={onFocusConsumed}
					onCommit={onCommit}
					onExit={onExit}
					onEscape={leaveEditor}
					readOnly={readOnly}
				/>
			) : null}

			{hasUi ? (
				// What the program draws, and what a copy of the cell takes.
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
			) : !editing ? (
				<div className={docProgramHeadless}>
					<Tooltip>
						<TooltipTrigger asChild>
							<Badge variant="dashed" size="sm" className={docProgramHeadlessChip}>
								No view
							</Badge>
						</TooltipTrigger>
						<TooltipContent side="bottom">This cell draws no ui refs</TooltipContent>
					</Tooltip>
				</div>
			) : null}
		</div>
	);
}

/** A bare row's name, once it has stayed bare a moment: a cell about to load never flashes it. */
export function BareName({ name }: { name: string }) {
	const shown = useAfter(true, VIEW_LOADER_DELAY_MS);
	return (
		<Text tone="muted" size="sm" className="truncate" data-cell-bare="">
			{shown ? name : null}
		</Text>
	);
}
