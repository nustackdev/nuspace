// A program cell's interior: live Nu output, and its source.
//
// Per cell, never per plane. v0 had one code/display toggle for the whole
// document, which meant editing anything restarted everything. Here each
// cell flips independently, its neighbours keep running, and a save restarts
// exactly one cell. That is most of the DX win in this task.
//
// There is no chrome in here. The cell id, its status and the code toggle
// live in the gutter's menu (see ./Gutter.tsx), so what is left below is
// purely what the program produced. A cell that died says so in what it
// draws: its own session draws the error into its ui, so it shows with
// nothing watched. A cell that draws nothing keeps one quiet line, a "No
// view" chip, on any plane, so it is never an invisible gap; an open editor
// stands in for it.
//
// A cell whose view has not arrived yet is not the same as one that draws
// nothing. Whether its program holds ui refs at all (`draws`) is its node's,
// which the frame asks for only once the view is late (./CellFrame.tsx). One
// that does not gets the chip as that lands. One that does (or one not said
// yet) waits: nothing for the kit's skeleton delay, so a quick view never
// flashes a placeholder, then a skeleton until the view lands. The wait
// happens once: a cell that drew and then cleared its view gets the chip,
// never the skeleton again.
//
// The source is fed only while the editor is open (`useSource`): a cell at
// rest asks for nothing. Until it lands the editor holds a skeleton line.

import type { Path } from "@nustackdev/ui-core";
import {
	Badge,
	NodeView,
	Skeleton,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@nustackdev/ui-kit";
import { useCallback, useEffect, useRef } from "react";
import {
	docProgram,
	docProgramFields,
	docProgramHeadless,
	docProgramHeadlessChip,
	docProgramLoadingLine,
} from "../design";
import type { FocusReq } from "../plane/base/state";
import type { ExitDir } from "../plane/base/types";
import { useSource } from "../space/store";
import { CellSkeleton } from "./CellSkeleton";
import { SourceEditor } from "./Code";

export type ProgramProps = {
	/** The cell: whose source the editor opens. */
	id: string;
	/** Whether the program draws, per its node. Null: not said, or not asked yet. */
	draws: boolean | null;
	/** Where this cell's own refs live in the tree. See ./address.ts. */
	uiPath: Path;
	/** Whether anything drew at `uiPath`. */
	hasUi: boolean;
	editing: boolean;
	focusReq: FocusReq | null;
	onFocusConsumed: () => void;
	/**
	 * What the program draws has mounted. Heard after everything inside it
	 * mounted in the same commit, so a document drawn there has registered.
	 */
	onDrawn?: () => void;
	/** A submit: `changed` when it differs from the source held. */
	onCommit: (source: string, changed: boolean) => void;
	onExit: (dir: ExitDir, column: number | undefined) => void;
	onSelectSelf: () => void;
	onSetEditing: (on: boolean) => void;
	/** The plane is read-only: an open source shows but never saves. */
	readOnly?: boolean;
};

export function ProgramCell(props: ProgramProps) {
	const {
		id,
		draws,
		uiPath,
		hasUi,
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

	// Once a view has shown, an empty cell cleared it: no waiting again.
	const drewOnce = useRef(false);
	if (hasUi) drewOnce.current = true;
	// No view mounted, nothing else in its place, and one may still come.
	const waiting = !hasUi && !drewOnce.current && !editing && draws !== false;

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
		<div className={docProgram} data-cell-program="">
			{editing ? (
				<OpenSource
					id={id}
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
				<CellSkeleton />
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

/** The source editor, its source fed while it is open. A skeleton line until the source lands. */
function OpenSource({
	id,
	onCommit,
	...props
}: Pick<ProgramProps, "focusReq" | "onFocusConsumed" | "onExit" | "readOnly" | "onCommit"> & {
	id: string;
	onEscape: (unsaved: boolean) => void;
}) {
	const row = useSource(id);
	const source = row?.source;
	const commit = useCallback((next: string) => onCommit(next, next !== source), [onCommit, source]);
	if (source === undefined)
		return (
			<div aria-busy="true" data-source-loading="">
				<Skeleton shape="text" className={docProgramLoadingLine} />
			</div>
		);
	return <SourceEditor {...props} source={source} onCommit={commit} />;
}
