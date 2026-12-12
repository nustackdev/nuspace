// CellFrame: the generic frame around every cell a PlaneRef shows. The
// PlaneRef mounts one per id it draws and never reads a cell itself: the
// frame asks for its own data, so not shown means not sent.
//
// As it mounts it registers its id in its slot's shown list (./shown.ts);
// the server then feeds the space store that id's node (name, source, draws,
// classes) and its status in the slot's run (../space/store.ts). It draws:
//
//   the cell's UI    what the cell's prog draws, at `<shell>/ui/<slot>/<id>`
//                    (../slot/address.ts), through `NodeView` (./Program.tsx)
//   its status       a glyph while it is not idle, the error in place
//   its wait         its own skeleton until its node lands, holding the name
//                    it last had a moment, so a cell never blanks: there is
//                    no all-or-nothing gate over the plane
//   No view          a cell that draws nothing keeps one quiet line
//   its source       the editor, saved as SpaceRef `set_prog`, read-only on a
//                    plane that is not editable
//   its gutter       the grip and the menu: info, copy id, source, restart,
//                    delete (all SpaceRef), plus what the PlaneRef hands it:
//                    the drag (its arrangement's), add and transfer (Edit)
//
// `frame` is the prog's: `full` draws the row with its gutters, `bare` the
// cell's body alone, no gutter, no chrome (a chat's bubbles, the phone).
//
// The editor's own wiring (caret, selection, the source a plane opens, a
// press in the row, the drop marks of a drag) is the PlaneRef's to hand in
// (../plane/Plane.tsx); left out, the frame keeps its source toggle to
// itself and its delete is a plain SpaceRef remove.
//
// Nothing here knows what the cell draws. A press inside it is reported
// (`onPress`) and the plane decides what a drag from there means; the keys
// of what it draws are that editor's own. Where the caret is, it does say
// (`onCaret`): in what the cell draws, elsewhere in its row, or gone from it.

import type { Path } from "@nustackdev/ui-core";
import { pathKey, Skeleton, StatusDot } from "@nustackdev/ui-kit";
import type * as React from "react";
import { type ReactNode, useCallback, useMemo, useRef, useState } from "react";
import {
	CELL_STATUS,
	cellFrameBare,
	cellFrameName,
	cellFrameStatus,
	docCell,
	docCellRow,
	docProgramLoading,
	docProgramLoadingLine,
	docProgramLoadingLineShort,
} from "../design";
import { LAYOUT_ROW } from "../plane/layout/attrs";
import type { FocusReq } from "../plane/state";
import type { CellStatus, ExitDir } from "../plane/types";
import { deletedCells } from "../refs/toast";
import { uiPath } from "../slot/address";
import type { SlotId } from "../slot/id";
import { removeNodes, restartNode, setProg } from "../space/ref";
import { useSpaceGone, useSpaceNode, useSpaceStatus } from "../space/store";
import { LeftGutter, RightGutter } from "./Gutter";
import { ProgramCell } from "./Program";
import { useShown } from "./shown";

/** How a frame draws: the row with its gutters, or the body alone. */
export type Frame = "full" | "bare";

export type CellFrameProps = {
	/** The ShellRef node: the slot's UI hangs under it. */
	shell: Path;
	slot: SlotId;
	/** The plane the cell sits in: its parent, for every entry op. */
	plane: string;
	id: string;
	frame?: Frame;
	/** The plane takes edits: delete, add and drag show. Off, read-only. */
	editable?: boolean;
	/** The arrangement's drag, from the grip. `onClick` runs when it never becomes a drag. */
	onDrag?: (e: React.PointerEvent, onClick: () => void) => void;
	/** Edit's add below the cell, and above it where the plane can put one. */
	onPlus?: () => void;
	onPlusAbove?: () => void;
	/** Edit's transfer: open the plane picker for this cell. */
	onTransfer?: () => void;
	/** Select the cell and hand the plane the keyboard. */
	onSelect?: () => void;
	/** Source open, where the plane decides; left out, the frame's own toggle. */
	editing?: boolean;
	onSetEditing?: (on: boolean) => void;
	focusReq?: FocusReq | null;
	onFocusConsumed?: () => void;
	onExit?: (dir: ExitDir, column: number | undefined) => void;
	/** What the cell draws has mounted. */
	onDrawn?: () => void;
	selected?: boolean;
	dragging?: boolean;
	/** Drawn over the cell's box: the arrangement's drop marks. */
	marks?: ReactNode;
	/** Part of a multi-cell selection. */
	selectedStrong?: boolean;
	/** Drawn but not shown: an input line stands in for it, or it is leaving. */
	hidden?: boolean;
	/** It is alone on its row: the row a drag reads, named by this cell. */
	alone?: boolean;
	setEl?: (el: HTMLElement | null) => void;
	/** A plain primary-button press landed inside the cell. */
	onPointerIn?: () => void;
	/** A press anywhere in the row: the plane may start a range select from it. */
	onPress?: (e: React.PointerEvent) => void;
	/**
	 * The caret arrived in what the cell draws ("ui") or elsewhere in its
	 * row, or left it (null); `nowhere` when it left for no other element.
	 */
	onCaret?: (where: "ui" | "row" | null, nowhere?: boolean) => void;
	/** The plane's delete, in place of a plain SpaceRef remove. */
	onDelete?: () => void;
};

const IDLE = (id: string): CellStatus => ({ cell_id: id, state: "idle", error: null });

export function CellFrame(props: CellFrameProps) {
	const { shell, slot, plane, id, frame = "full", editable = false } = props;
	useShown(slot, id);
	const node = useSpaceNode(id);
	const gone = useSpaceGone(id);
	const status = useSpaceStatus(slot, id) ?? IDLE(id);
	const key = pathKey(shell);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const at = useMemo(() => uiPath(shell, slot, id), [key, slot, id]);

	// The source toggle: the plane's when it hands one, else the frame's own.
	const [ownEditing, setOwnEditing] = useState(false);
	const editing = props.editing ?? ownEditing;
	const setEditing = props.onSetEditing ?? setOwnEditing;
	const nothing = useCallback(() => {}, []);

	// The name held while the node is on its way back.
	const held = useRef("");
	if (node) held.current = node.name || node.title;

	const body =
		node && node.source !== undefined ? (
			<ProgramCell
				source={node.source}
				draws={node.draws ?? null}
				uiPath={at}
				status={status}
				editing={editing}
				focusReq={props.focusReq ?? null}
				onFocusConsumed={props.onFocusConsumed ?? nothing}
				onDrawn={props.onDrawn}
				onCommit={(src) => (src === node.source ? restartNode(slot, id) : setProg(id, src))}
				onExit={props.onExit ?? nothing}
				onSelectSelf={props.onSelect ?? nothing}
				onSetEditing={setEditing}
				readOnly={!editable}
			/>
		) : gone ? null : (
			<FrameWait name={held.current} />
		);
	const glyph = status.state === "idle" ? null : <StatusGlyph status={status} />;

	if (frame === "bare") {
		return (
			<div className={cellFrameBare} data-cell={id} data-frame="bare">
				{glyph}
				{body}
			</div>
		);
	}

	const remove =
		props.onDelete ??
		(() => {
			removeNodes([id], plane);
			deletedCells([id], plane);
		});
	const { onCaret, onPointerIn } = props;
	return (
		// biome-ignore lint/a11y/noStaticElementInteractions: a mousedown anywhere in a cell hands control to that cell's own editor
		<div
			ref={props.setEl}
			data-cell={id}
			data-frame="full"
			{...(props.alone ? { [LAYOUT_ROW]: id } : {})}
			hidden={props.hidden}
			data-selected={props.selected && !props.selectedStrong ? "" : undefined}
			className={docCellRow({ dragging: props.dragging })}
			onPointerDown={props.onPress}
			onMouseDown={(e) => {
				// A plain click inside a cell leaves cell-selection mode;
				// the cell's own editor takes over from here.
				if (e.button === 0) onPointerIn?.();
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
				info={{ id, parent: plane, slot }}
				state={status.state}
				error={status.error}
				editing={editing}
				onSetEditing={setEditing}
				onDrag={props.onDrag}
				onPlus={props.onPlus}
				onPlusAbove={props.onPlusAbove}
				onDelete={remove}
				onRestart={() => restartNode(slot, id)}
				onTransfer={props.onTransfer}
				onSelect={props.onSelect}
			/>
			<div className={docCell({ selected: props.selected })} data-cell-body="">
				{props.marks}
				{glyph}
				{body}
			</div>
			{editable && props.onPlus ? <RightGutter onPlus={props.onPlus} /> : null}
		</div>
	);
}

/** The status as a glyph: a dot of the state's tone, pulsing while it is on its way. */
function StatusGlyph({ status }: { status: CellStatus }) {
	const token = CELL_STATUS[status.state];
	return (
		<span className={cellFrameStatus} data-cell-status={status.state} title={token.label}>
			<StatusDot tone={token.tone} pulse={token.transient} />
		</span>
	);
}

/** A frame whose node is on its way: its skeleton, under the name it last had. */
function FrameWait({ name }: { name: string }) {
	return (
		<div className={docProgramLoading} aria-busy="true" data-frame-loading="">
			{name ? <span className={cellFrameName}>{name}</span> : null}
			<Skeleton shape="text" className={docProgramLoadingLine} />
			<Skeleton shape="text" className={docProgramLoadingLineShort} />
		</div>
	);
}
