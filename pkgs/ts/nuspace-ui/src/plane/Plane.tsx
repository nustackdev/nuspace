// A plane's editor: its cells, as a document you write in. The body of the
// PlaneRef (./PlaneRef.tsx), which reads the props the plane's prog paints
// and hands them in: the ids it shows and how they are arranged, its width,
// its frame and its lock.
//
// `editable` is the lock and Edit together: with them you get the insert
// affordances, delete and transfer, a source you can edit and the keyboard.
// The arrangement (List or Layout, ./writes.ts) brings the drag, the
// keyboard move and, for Layout, strips and their resize, all behind the
// same lock. Without it the same cells render their output and keep a
// reduced gutter: copy the id, and read the source.
//
// Everything structural lives in this directory and nowhere else: ordering,
// keyboard, selection, focus, the input lines and the slash menu, drag
// reorder, cell lifecycle. No library supplies any of it, because no library
// knows what a running Nu cell is. This file is the composition root: it
// builds the plane's one API (./api.ts) out of the concern folders, renders
// each cell in its CellFrame (../cellframe), and routes intents
// (./intents.ts):
//
//   structure/   create, the one remove, the keyboard move
//   layout/      how the cells are drawn (rows, strips), and dragging them
//                within the plane or to a sidebar row
//   selection/   the cell-selection keyboard, box and range select
//   focus/       focus requests, navigation, the cells' documents
//   input/       the input lines and the `/` menu
//   sugar/       the sets of rules bound to a class, the only class-aware code
//
// Every write goes to its owner (./writes.ts): SpaceRef for the space, the
// PlaneRef's own events for what the prog keeps.
//
// The core is kind-blind and works with no sugar at all: the input line
// opens the menu, cells are created, selected, moved and deleted, and the
// caret travels as it always has.
//
// The cells draw from the plane's layout (./layout/model.ts): a cell alone
// on its row, or a strip of columns side by side at their shares (./layout/
// Strip.tsx); a List is one cell per row. A row has no id: React keys it,
// and a drag reads it, by its first cell. The core reads the cells in the
// layout's reading order, so the caret and the selection walk what is
// drawn. Each cell's record (name, source, status) comes off the space store
// (./cells.ts), fed for the ids the frames show. A cell's markdown editor is
// found through the kit by the cell's address and talks back only in
// intents, so nothing here reads an editor's DOM or moves its caret from
// outside.
//
// The editor's own state (selection, caret, ghosts) is the slot's (LOCAL on
// its Slot node, ./state.ts), so a run restart, which redraws the PlaneRef,
// keeps it.

import type { Path } from "@nustackdev/ui-core";
import { markdownAt, pathKey } from "@nustackdev/ui-kit";
import type * as React from "react";
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CellFrame, type Frame } from "../cellframe/CellFrame";
import {
	docBoxSelect,
	docColumn,
	docContentTrack,
	docDropIndicator,
	docRow,
	docTail,
	type PlaneWidth,
} from "../design";
import { deletedCells } from "../refs/toast";
import { uiPath as cellUiPath, slotPath } from "../slot/address";
import { ask } from "../space/ref";
import type { FocusRequest, PlaneApi, PlaneHandle, PlaneModel } from "./api";
import { usePlaneCells } from "./cells";
import { keyboardBusy } from "./focus/focusable";
import { useCaret } from "./focus/useCaret";
import { useEditors } from "./focus/useEditors";
import { useFocusRouting } from "./focus/useFocusRouting";
import { Ghost } from "./input/Ghost";
import { SlashMenu } from "./input/SlashMenu";
import { useGhosts } from "./input/useGhosts";
import { useSlash } from "./input/useSlash";
import { defaultSpecOf, type InputIntent, inputHint, type Router, router } from "./intents";
import { DropMarks } from "./layout/DropMarks";
import { LAYOUT_PLANE, type Mark, startDrag, useDragged, useDragMark } from "./layout/drag";
import { inReadingOrder, linesAbove, resized, rowKey } from "./layout/model";
import { Strip } from "./layout/Strip";
import { useBoxSelect } from "./selection/useBoxSelect";
import { useCellKeys } from "./selection/useCellKeys";
import {
	type EditorPatch,
	type InputLine,
	patchEditor,
	pruneEditor,
	readEditor,
	useEditorState,
} from "./state";
import { useStructure } from "./structure/useStructure";
import { sugars as SUGARS, type Sugar } from "./sugar";
import { TransferPicker } from "./TransferPicker";
import { coerceTargets, type Target, targetsFrom } from "./transfer";
import { type CellSpec, isBad, type LayoutRow } from "./types";
import type { PlaneWrites } from "./writes";

const NO_CELL_SPECS: CellSpec[] = [];

export function Plane({
	shell,
	slot,
	planeId,
	ids,
	layout,
	cellSpecs = NO_CELL_SPECS,
	editable,
	arrange,
	width,
	frame = "full",
	writes,
	handleRef,
	onTitle,
	focused = false,
	sugars = SUGARS,
	header,
	footer,
}: {
	/** The ShellRef node: the slot and every cell's ui hang under it. */
	shell: Path;
	slot: string;
	planeId: string;
	/** The ids the prog shows. */
	ids: readonly string[];
	/** How they are drawn: the Layout's rows, one row per cell for a List. */
	layout: LayoutRow[];
	/** The registered Cells, in order: the `/` menu's rows. */
	cellSpecs?: CellSpec[];
	/** The lock and Edit: false draws the same cells, output only. */
	editable: boolean;
	/** The arrangement takes a reorder (drag, keys, resize), under the same lock. */
	arrange: boolean;
	/** The plane's width setting: how wide its grid runs, at most. */
	width: PlaneWidth;
	/** How much of each CellFrame shows. */
	frame?: Frame;
	writes: PlaneWrites;
	/** Filled with what the slot above holds of this plane (./api.ts). */
	handleRef?: React.RefObject<PlaneHandle | null>;
	/** The caret into the title above, at its start or end. Left out for a
	 *  host with no title, and the plane takes the keyboard instead. */
	onTitle?: (at: "start" | "end") => void;
	/** Its slot is the focused one as it opens: an empty plane takes the caret. */
	focused?: boolean;
	/** The sugar sets. The registry's (./sugar) unless a test hands its own. */
	sugars?: readonly Sugar[];
	/** Drawn first, over the cells: a List window's more line. */
	header?: React.ReactNode;
	/** Drawn right under the last cell: a List window's more line. */
	footer?: React.ReactNode;
}) {
	const shown = usePlaneCells(slot, ids);
	// The layout's reading order: what the caret, the selection and the keys walk.
	const cells = useMemo(() => inReadingOrder(shown, layout), [shown, layout]);
	const shellKey = pathKey(shell);
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const editorPath = useMemo(() => slotPath(shell, slot), [shellKey, slot]);
	// Per slot: two planes side by side never share a selection or a ghost.
	const editor = useEditorState(editorPath);
	const live = useMemo(() => new Set(cells.map((c) => c.id)), [cells]);
	// What names a cell no longer shown is let go.
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	useEffect(() => {
		patchEditor(editorPath, (e) => pruneEditor(e, live));
	}, [live, shellKey, slot]);

	const rootRef = useRef<HTMLDivElement | null>(null);
	const elRefs = useRef(new Map<string, HTMLElement>());
	const endGhost = useRef<HTMLInputElement | null>(null);
	const plusGhost = useRef<HTMLInputElement | null>(null);

	const index = useCallback((id: string) => cells.findIndex((b) => b.id === id), [cells]);

	const patch = useCallback((p: EditorPatch) => patchEditor(editorPath, p), [editorPath]);
	const read = useCallback(() => readEditor(editorPath), [editorPath]);
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const editorOf = useCallback(
		(id: string) => markdownAt(cellUiPath(shell, slot, id))?.handle ?? null,
		[shellKey, slot],
	);

	const model: PlaneModel = {
		planeId,
		cells,
		layout,
		editor,
		patch,
		read,
		writes,
		index,
		editorOf,
		rootRef,
		elRefs,
		endGhost,
		plusGhost,
	};

	const {
		request,
		rekey,
		drop,
		release,
		registered,
		abandon,
		wake,
		focus,
		select,
		focusCell,
		step,
		beside,
		enterCell,
		setEditing,
		enterTop,
	} = useFocusRouting(model, { onTitle });
	const { create, remove, withdraw, moveSelected } = useStructure(model, {
		request,
		rekey,
		drop,
		focus,
		select,
	});
	const onCellKeys = useCellKeys(model, editable, arrange, {
		focusCell,
		enterCell,
		remove,
		moveSelected,
		release,
	});
	// A cell's grip: a drag within the plane or to a sidebar row
	// (./layout/drag.ts). A cell dragged is the one selected.
	const rows = useRef(layout);
	rows.current = layout;
	const dragCell = (e: React.PointerEvent, id: string, onClick?: () => void) =>
		startDrag(
			e,
			{ kind: "cell", plane: planeId, cell: id },
			{
				layout: () => rows.current,
				sides: writes.arrangement === "layout",
				onDrop: (op) =>
					op.kind === "arrange"
						? writes.arrange(rows.current, op.rows)
						: writes.transfer(id, op.to),
				onClick,
				onStart: () => patch({ selected: [id], anchor: id }),
			},
		);
	const mark = useDragMark(planeId);
	const dragged = useDragged();
	const { box, startBox, startRange } = useBoxSelect(model);
	const { slash, pickSlash, slashKey, moveSlash } = useSlash(model, cellSpecs, {
		create,
		withdraw,
	});

	// Intents are heard at event time, from the input lines and the cells'
	// markdown editors: they reach this render's routing through a ref.
	const routing = useRef<Router | null>(null);
	const line = useRef<((l: InputLine) => PlaneApi) | null>(null);
	const route = useCallback((after: string | null, i: InputIntent, l: InputLine) => {
		const lineApi = line.current?.(l);
		return lineApi ? (routing.current?.input(after, i, lineApi) ?? false) : false;
	}, []);

	const { ghostProps, openInput, standIn, putAway } = useGhosts(model, {
		focusCell,
		focus,
		select,
		drop,
		wake,
		slashKey,
		route,
		hint: editable ? inputHint(sugars, cellSpecs) : undefined,
	});

	const api: PlaneApi = {
		cells,
		index,
		editor: editorOf,
		defaultSpec: (cls) => defaultSpecOf(cellSpecs, cls),
		beside,
		create: (at, spec, want) => create(at, spec, want),
		remove,
		withdraw,
		focus: (target) => focus(target),
		select,
		openInput,
		standIn,
	};
	// What a sugar gets for an intent from an input line: the same api, with
	// a create that asks for focus fed by that line until it lands, so the
	// keys typed meanwhile stay in the line and go along with the request,
	// and a focus that takes a summoned line away as the caret leaves it.
	line.current = (l) => ({
		...api,
		create: (at, spec, want?: FocusRequest) => create(at, spec, want, want ? l : undefined),
		focus: (target) => {
			if (l === "summoned") patch({ ghost: null });
			focus(target);
		},
	});
	routing.current = router({
		sugars,
		cellSpecs,
		editable,
		cells,
		api,
		core: { step: (c, dir) => step(c, dir), enterTop },
	});

	const { caret } = useCaret(model, { sugars, editable, focus });

	// The cell whose "Move to plane" picker is open, null for none. Opening
	// asks SpaceRef for the list afresh; it loads until the answer lands. A
	// pick sends the transfer and nothing else: the cell leaves when the prog
	// paints it gone.
	const [transferring, setTransferring] = useState<string | null>(null);
	const [answered, setAnswered] = useState<Target[] | null>(null);
	const targets = answered ? targetsFrom(answered, planeId) : null;
	const openTransfer = (id: string) => {
		setAnswered(null);
		ask("targets", {}, (value) => setAnswered(coerceTargets(value)));
		setTransferring(id);
	};

	useEditors(shell, slot, cells, {
		intent: (cell, i) => routing.current?.editor(cell, i) ?? false,
		registered,
		vanished: abandon,
	});

	// A cell that ships saying it draws nothing, or whose program died or
	// stopped, will never draw a markdown editor: what waits for one is let go,
	// and text an input line fed it goes back into the line.
	useEffect(() => {
		for (const c of cells) {
			const over = c.draws === false || isBad(c.status.state) || c.status.state === "stopped";
			if (!over || editorOf(c.id)) continue;
			if (editor.requests.some((r) => r.cellId === c.id && r.to === "document")) abandon(c.id);
		}
	}, [cells, editor.requests, editorOf, abandon]);

	// What the slot holds: the title's intents, and a press anywhere in it.
	const pressRef = useRef(startBox);
	pressRef.current = startBox;
	useEffect(() => {
		if (!handleRef) return;
		handleRef.current = {
			title: (i) => routing.current?.title(i) ?? false,
			press: (e) => {
				release();
				pressRef.current(e);
			},
		};
		return () => {
			handleRef.current = null;
		};
	}, [handleRef, release]);

	// An empty plane opens with the caret in its end line: there is nothing
	// else on it to write in, so a new plane is typed into at once. Once, as
	// it opens, and only in the focused slot. One with cells keeps the
	// keyboard where it was, and so does a dialog or a field being typed in.
	// biome-ignore lint/correctness/useExhaustiveDependencies: on open, never again
	useEffect(() => {
		if (focused && cells.length === 0 && !keyboardBusy()) endGhost.current?.focus();
	}, []);

	// -- Render ---------------------------------------------------------------

	const setEl = useCallback((id: string, el: HTMLElement | null) => {
		if (el) elRefs.current.set(id, el);
		else elRefs.current.delete(id);
	}, []);

	// A read-only plane keeps its selection (a box selects there too, to copy)
	// and its open sources, which show read-only.
	const selectedIds = editor.selected;
	const multi = selectedIds.length > 1;
	const editingIds = editor.editing;
	const lastId = cells.length ? cells[cells.length - 1].id : null;

	// One cell's row, and the input line under it when one is open there.
	const byId = new Map(cells.map((c) => [c.id, c]));
	const above = linesAbove(layout);
	const renderCell = (id: string, alone?: boolean) => {
		const cell = byId.get(id);
		if (!cell) return null;
		const selected = selectedIds.includes(cell.id);
		const editing = editingIds.includes(cell.id);
		const source = editor.requests.find((r) => r.cellId === cell.id && r.to === "source") ?? null;
		// An input line is showing what this cell is waiting to take, or
		// another cell still holds the markdown it will be handed (a
		// split's tail), so the cell stays out of sight until it has it
		// rather than flash empty. One that died shows its error instead,
		// and one that will never take it is let go (the exits above).
		// An editor drawn but not yet open for editing is still waiting:
		// the cell shows in the render that readies its request, and the
		// text lands in it before that render paints (./focus/useFocusRouting.ts),
		// so the line hands over to the cell in place, in one frame. Until
		// then the text stays in sight where it is, in the line or in the
		// cell it is cut from, and Escape in the line lets it go.
		const fed =
			!cell.status.error &&
			editor.requests.some((r) => r.cellId === cell.id && (r.line || r.markdown) && !r.ready);
		return (
			<>
				<CellFrame
					shell={shell}
					slot={slot}
					plane={planeId}
					id={cell.id}
					frame={frame}
					editable={editable}
					hidden={fed || editor.ghost?.replace === cell.id || editor.leaving.includes(cell.id)}
					selected={selected}
					selectedStrong={selected && multi}
					editing={editing}
					focusReq={source}
					dragging={dragged === cell.id}
					marks={<DropMarks mark={markOn(mark, cell.id)} />}
					alone={alone}
					setEl={(el) => setEl(cell.id, el)}
					onPointerIn={() => {
						if (editor.selected.length > 0) patch({ selected: [], anchor: null });
					}}
					onSetEditing={(on) => setEditing(cell.id, on)}
					onDrag={arrange ? (e, onClick) => dragCell(e, cell.id, onClick) : undefined}
					onDelete={() => {
						remove([cell.id]);
						deletedCells([cell.id], planeId);
					}}
					onTransfer={editable ? () => openTransfer(cell.id) : undefined}
					// A text selection dragged out of what a document draws
					// becomes a cell selection. The grip has its own drag.
					onPress={
						editable
							? (e) => {
									const inUi = (e.target as Element).closest?.("[data-cell-ui]");
									if (inUi && editorOf(cell.id)) startRange(e, cell.id);
								}
							: undefined
					}
					// Make room, do not make a cell. What goes here is
					// whatever gets picked next.
					onPlus={editable ? () => openInput(cell.id) : undefined}
					onPlusAbove={
						editable && above.has(cell.id) ? () => openInput(above.get(cell.id) ?? null) : undefined
					}
					onSelect={() => select([cell.id])}
					// Drawn, and its markdown editor (if it has one) mounted in the same
					// commit, before this hears it: none, open for editing or
					// not, means none is coming. One mounted read-only waits.
					onDrawn={() => {
						if (markdownAt(cellUiPath(shell, slot, cell.id)) === null) {
							abandon(cell.id);
						}
					}}
					onFocusConsumed={() => {
						if (source) drop((r) => r.id === source.id);
					}}
					onExit={(dir, column) => step(cell.id, dir, column)}
					onCaret={(where, nowhere) => caret(cell, where, nowhere)}
				/>
				{editable && editor.ghost?.after === cell.id ? (
					<div className={docRow}>
						<Ghost {...ghostProps(cell.id, true)} />
					</div>
				) : null}
			</>
		);
	};

	return (
		// biome-ignore lint/a11y/noStaticElementInteractions: the plane is the keyboard owner in cell-selection mode
		<div
			ref={rootRef}
			tabIndex={-1}
			onKeyDown={onCellKeys}
			className={`${docColumn(width)} outline-none`}
			{...{ [LAYOUT_PLANE]: planeId }}
		>
			{header}
			{editable && editor.ghost?.after === null ? (
				<div className={docRow}>
					<Ghost {...ghostProps(null, true)} />
				</div>
			) : null}
			{layout.map((row) =>
				row.kind === "cell" ? (
					<Fragment key={row.cell}>{renderCell(row.cell, true)}</Fragment>
				) : (
					<Strip
						key={rowKey(row)}
						row={row}
						editable={arrange}
						dropAbove={mark?.kind === "strip" && mark.row === rowKey(row)}
						renderCell={(id) => renderCell(id)}
						onResize={(shares) => {
							const next = resized(layout, rowKey(row), shares);
							if (next) writes.arrange(layout, next);
						}}
					/>
				),
			)}
			{mark?.kind === "end" ? (
				<div className={docRow}>
					<div className={`${docContentTrack} relative h-0`}>
						<span className={docDropIndicator} />
					</div>
				</div>
			) : null}
			{footer}
			{/* The permanent ghost is how an empty Plane is written on without
			    hunting for a control, so it goes with the rest of the authoring
			    affordances. */}
			{/* Not while a stand-in holds the last cell's place: one line there, not two. */}
			{editable && !(lastId && editor.ghost?.replace === lastId) ? (
				<div className={docRow}>
					<Ghost {...ghostProps(lastId, false)} hinted={cells.length === 0} />
				</div>
			) : null}
			{/* The run-off under the last cell, on every plane, editable or not.
			    Clicking it aims at the ghost when there is one. It spans all three
			    tracks: the whole width under the plane is somewhere to click. */}
			{/* biome-ignore lint/a11y/noStaticElementInteractions: the run-off under a document is a click target, not a control -- the keyboard reaches the same ghost by arrowing down */}
			<div
				className={docTail(editable)}
				onMouseDown={(e) => {
					// mousedown and not click, and preventDefault: the caret has to
					// land in the ghost, not in the empty div that was clicked.
					if (!editable || e.button !== 0) return;
					e.preventDefault();
					endGhost.current?.focus();
				}}
			/>

			{box ? <div className={docBoxSelect} style={box} /> : null}

			{editable && slash ? (
				<SlashMenu
					query={slash.query}
					cellSpecs={cellSpecs}
					index={slash.index}
					anchor={slash.anchor}
					onPick={pickSlash}
					onMove={moveSlash}
					onClose={putAway}
				/>
			) : null}

			<TransferPicker
				open={transferring !== null}
				targets={targets}
				onPick={(to) => {
					if (transferring) writes.transfer(transferring, to);
				}}
				onClose={(picked) => {
					// Dismissed, the cell stays selected, so its keys work straight after.
					if (!picked && transferring) select([transferring]);
					setTransferring(null);
				}}
			/>
		</div>
	);
}

/** The part of a drag's mark that is drawn on cell `id`, null for none. */
function markOn(mark: Mark | null, id: string): Mark | null {
	return mark && "cell" in mark && mark.cell === id ? mark : null;
}
