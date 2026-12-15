// A plane's editor: its cells, as a document you write in. The body of the
// PlaneRef (./PlaneRef.tsx), which reads the props the plane's prog paints
// and hands them in: the ids it shows and how they are arranged, its View
// settings, and what its switches offer (`can`, ./ref.ts `canOf`).
//
//   can.arrange  the drag, the keyboard move and, for Layout, drops beside a
//                cell and strip resize. Off, the grip is the menu icon
//   can.insert   input lines between cells, the `+`, the `/` menu there,
//                the prose split
//   can.append   the end line alone (an add with the arrangement off)
//   can.remove   delete in the menu and the keys, the prose merge, transfer
//
// Every source stays editable and every cell selectable, whatever is off.
//
// Everything structural lives under ../ and nowhere else: ordering,
// keyboard, selection, focus, the input lines and the slash menu, drag
// reorder, cell lifecycle. No library supplies any of it, because no library
// knows what a running Nu cell is. This file is the composition root: it
// builds the plane's one API (./api.ts) out of the concern folders, renders
// each cell in its CellFrame (../../cellframe), and routes intents
// (./intents.ts):
//
//   ../cells/structure/     create, the one remove, the keyboard move
//   ../arrangement/layout/  how the cells are drawn (rows, strips), and
//                           dragging them within the plane or to a sidebar row
//   ../cells/selection/     the cell-selection keyboard, box and range select
//   ../cells/focus/         focus requests, navigation, the cells' documents
//   ../cells/input/         the input lines and the `/` menu
//   ../cells/sugar/         the sets of rules bound to a class, the only
//                           class-aware code
//
// Every write goes to its owner (./writes.ts): SpaceRef for the space, the
// PlaneRef's own events for what the prog keeps.
//
// The core is kind-blind and works with no sugar at all: the input line
// opens the menu, cells are created, selected, moved and deleted, and the
// caret travels as it always has.
//
// The cells draw from the plane's layout (../arrangement/layout/model.ts): a cell alone
// on its row, or a strip of columns side by side at their shares (../arrangement/layout/
// Strip.tsx); a List is one cell per row. A row has no id: React keys it,
// and a drag reads it, by its first cell. The core reads the cells in the
// layout's reading order, so the caret and the selection walk what is
// drawn. The plane walks ids: each cell's record (name, source, status) is
// read off the space store when it is read (./cells.ts), never rendered for
// and never asked for: what draws a fact holds its row.
//
// A List holds the cells its prog keeps (the server's) and draws them through
// `list` (../arrangement/list/List.tsx, handed in by the PlaneRef), which may
// mount only the ones near the view; a request for a cell not mounted brings
// it into view (`reveal`) so it draws and takes what waits for it. Without
// `list` every row is drawn. A Layout draws its rows whole for now. Each
// cell is a `PlaneCell`, memoized
// on what it shows and reading its own facts, so a change to one cell's row
// or status re-renders that cell alone, and the plane not at all. A cell that slides out of a window has not left the plane: the
// editor's state for it (selection, caret, requests) stays. Only a cell whose
// entry here is dropped or removed (../../space/store.ts `onDropped`), or a
// Layout's rows let go, leaves. A cell's markdown editor is
// found through the kit by the cell's address and talks back only in
// intents, so nothing here reads an editor's DOM or moves its caret from
// outside.
//
// The editor's own state (selection, caret, ghosts) is the slot's (LOCAL on
// its Slot node, ./state.ts), so a run restart, which redraws the PlaneRef,
// keeps it.

import type { Path } from "@nustackdev/ui-core";
import { markdownAt, pathKey, SKELETON_DELAY_MS, useAfter } from "@nustackdev/ui-kit";
import type * as React from "react";
import { Fragment, memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CellFrame, type CellFrameProps, type Frame } from "../../cellframe/CellFrame";
import {
	docBoxSelect,
	docColumn,
	docContentTrack,
	docDropIndicator,
	docRow,
	docTail,
	type PlaneWidth,
} from "../../design";
import { deletedCells } from "../../refs/toast";
import { uiPath as cellUiPath, drawnRun, slotPath, useDrawnRun } from "../../slot/address";
import { cellKey, onDropped } from "../../space/store";
import { DropMarks } from "../arrangement/layout/DropMarks";
import {
	LAYOUT_PLANE,
	type Mark,
	startDrag,
	useDragged,
	useDragMark,
} from "../arrangement/layout/drag";
import { linesAbove, resized, rowKey } from "../arrangement/layout/model";
import { Strip } from "../arrangement/layout/Strip";
import { keyboardBusy } from "../cells/focus/focusable";
import { useCaret } from "../cells/focus/useCaret";
import { useEditors } from "../cells/focus/useEditors";
import { useFocusRouting } from "../cells/focus/useFocusRouting";
import { Ghost } from "../cells/input/Ghost";
import { SlashMenu } from "../cells/input/SlashMenu";
import { useGhosts } from "../cells/input/useGhosts";
import { useSlash } from "../cells/input/useSlash";
import { useBoxSelect } from "../cells/selection/useBoxSelect";
import { useCellKeys } from "../cells/selection/useCellKeys";
import { useStructure } from "../cells/structure/useStructure";
import { sugars as SUGARS, type Sugar } from "../cells/sugar";
import { TransferPicker } from "../cells/transfer/TransferPicker";
import { targetsFrom, useTargets } from "../cells/transfer/transfer";
import type { FocusRequest, PlaneApi, PlaneHandle, PlaneModel } from "./api";
import { cellOver, useCellFacts, usePlaneCells } from "./cells";
import { defaultSpecOf, type InputIntent, inputHint, type Router, router } from "./intents";
import type { ArrangementKind, Can } from "./ref";
import {
	type EditorPatch,
	type InputLine,
	patchEditor,
	pruneEditor,
	readEditor,
	useEditorState,
} from "./state";
import type { CellSpec, LayoutRow } from "./types";
import type { PlaneWrites } from "./writes";

const NO_CELL_SPECS: CellSpec[] = [];

export function Plane({
	shell,
	slot,
	planeId,
	kind = "list",
	ids,
	layout,
	cellSpecs = NO_CELL_SPECS,
	can,
	width,
	frame = "full",
	gutter = true,
	writes,
	handleRef,
	onTitle,
	focused = false,
	sugars = SUGARS,
	list,
	reveal,
}: {
	/** The ShellRef node: the slot and every cell's ui hang under it. */
	shell: Path;
	slot: string;
	planeId: string;
	/** How the prog arranges them: a List's ids are its window, a Layout's its rows. */
	kind?: ArrangementKind | null;
	/** The ids the prog shows, in reading order. */
	ids: readonly string[];
	/** How they are drawn: the Layout's rows, one row per cell for a List. */
	layout: LayoutRow[];
	/** The registered Cells, in order: the `/` menu's rows. */
	cellSpecs?: CellSpec[];
	/** What the switches offer (./ref.ts `canOf`). */
	can: Can;
	/** The plane's width setting: how wide its grid runs, at most. */
	width: PlaneWidth;
	/** How much of each CellFrame shows. */
	frame?: Frame;
	/** The bottom gutter: the empty run-off under the last cell. */
	gutter?: boolean;
	writes: PlaneWrites;
	/** Filled with what the slot above holds of this plane (./api.ts). */
	handleRef?: React.RefObject<PlaneHandle | null>;
	/** The caret into the title above, at its start or end. Left out for a
	 *  host with no title, and the plane takes the keyboard instead. */
	onTitle?: (at: "start" | "end") => void;
	/** Its slot is the focused one as it opens: an empty plane takes the caret. */
	focused?: boolean;
	/** The sugar sets. The registry's (../cells/sugar) unless a test hands its own. */
	sugars?: readonly Sugar[];
	/** A List's body: draws each id by `cell` (../arrangement/list/List.tsx). Unset: every row drawn. */
	list?: (cell: (id: string) => React.ReactNode) => React.ReactNode;
	/** Brings cell `id` into view, mounted or not. */
	reveal?: (id: string) => void;
}) {
	// In reading order already: what the caret, the selection and the keys walk.
	const shellKey = pathKey(shell);
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const runNow = useCallback(() => drawnRun(shell, slot), [shellKey, slot]);
	const cells = usePlaneCells(slot, planeId, runNow, ids);
	// The end line's hint at rest, once the plane has stayed empty past the
	// kit's skeleton delay: cells landing just after the plane opens never
	// flash it.
	const hinted = useAfter(cells.length === 0, SKELETON_DELAY_MS);
	const run = useDrawnRun(shell, slot);
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const editorPath = useMemo(() => slotPath(shell, slot), [shellKey, slot]);
	// Per slot: two planes side by side never share a selection or a ghost.
	const editor = useEditorState(editorPath);
	// What names a cell that left the plane is let go: for a Layout one its
	// rows let go, for any one whose entry here is dropped or lands removed.
	// A cell that slid out of the window is still the plane's, and keeps
	// what names it.
	const heldIds = useRef<readonly string[]>(ids);
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	useEffect(() => {
		const left = new Set<string>();
		if (kind === "layout") {
			const now = new Set(ids);
			for (const id of heldIds.current) if (!now.has(id)) left.add(id);
		}
		heldIds.current = ids;
		if (left.size) patchEditor(editorPath, (e) => pruneEditor(e, left, ids.length > 0));
	}, [ids, kind, shellKey, slot]);
	useEffect(
		() =>
			onDropped((table, keys) => {
				if (table !== "entries") return;
				// Also one the plane no longer shows (a List's remove landing first).
				const here = cellKey(planeId, "");
				const left = new Set(
					keys.filter((k) => k.startsWith(here)).map((k) => k.slice(here.length)),
				);
				if (!left.size) return;
				const was = readEditor(editorPath);
				const next = pruneEditor(was, left, heldIds.current.length > 0);
				if (next !== was) patchEditor(editorPath, next);
			}),
		[editorPath, planeId],
	);

	const rootRef = useRef<HTMLDivElement | null>(null);
	const elRefs = useRef(new Map<string, HTMLElement>());
	const endGhost = useRef<HTMLInputElement | null>(null);
	const plusGhost = useRef<HTMLInputElement | null>(null);

	const index = useCallback((id: string) => cells.findIndex((b) => b.id === id), [cells]);
	const byId = useMemo(() => new Map(cells.map((c) => [c.id, c])), [cells]);

	const patch = useCallback((p: EditorPatch) => patchEditor(editorPath, p), [editorPath]);
	const read = useCallback(() => readEditor(editorPath), [editorPath]);
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const editorOf = useCallback(
		(id: string) => markdownAt(cellUiPath(shell, slot, drawnRun(shell, slot), id))?.handle ?? null,
		[shellKey, slot],
	);

	const model: PlaneModel = {
		planeId,
		cells,
		layout,
		can,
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
	const onCellKeys = useCellKeys(model, can, {
		focusCell,
		enterCell,
		remove,
		moveSelected,
		release,
	});
	// A cell's grip: a drag within the plane or to a sidebar row
	// (../arrangement/layout/drag.ts). A cell dragged is the one selected.
	const rows = useRef(layout);
	rows.current = layout;
	const dragCell = (e: React.PointerEvent, id: string, onClick?: () => void) =>
		startDrag(
			e,
			{ kind: "cell", plane: planeId, cell: id },
			{
				layout: () => rows.current,
				sides: can.sides,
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
		hint: can.append ? inputHint(sugars, cellSpecs) : undefined,
	});

	const api: PlaneApi = {
		can,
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
		cells,
		api,
		core: { step: (c, dir) => step(c, dir), enterTop },
	});

	const { caret } = useCaret(model, { sugars, hints: can.insert, focus });

	// The cell whose "Move to plane" picker is open, null for none. Opening
	// asks SpaceRef for the list afresh; it loads until the answer lands. A
	// pick sends the transfer and nothing else: the cell leaves when the prog
	// paints it gone.
	const [transferring, setTransferring] = useState<string | null>(null);
	const paged = useTargets(transferring !== null);
	const targets = useMemo(
		() => (paged.targets ? targetsFrom(paged.targets, planeId) : null),
		[paged.targets, planeId],
	);
	const openTransfer = (id: string) => setTransferring(id);

	useEditors(shell, slot, run, cells, {
		intent: (cell, i) => routing.current?.editor(cell, i) ?? false,
		registered,
		vanished: abandon,
	});

	// A cell that ships saying it draws nothing, or whose program died or
	// stopped, will never draw a markdown editor: what waits for one is let go,
	// and text an input line fed it goes back into the line. Checked here when
	// a request comes, and by the cell itself (`PlaneCell`) when it goes over.
	const letGo = useCallback(
		(id: string) => {
			if (editorOf(id)) return;
			const waits = readEditor(editorPath).requests.some(
				(r) => r.cellId === id && r.to === "document",
			);
			if (waits) abandon(id);
		},
		[editorOf, editorPath, abandon],
	);
	useEffect(() => {
		for (const r of editor.requests) {
			if (r.to !== "document") continue;
			const cell = byId.get(r.cellId);
			if (cell && cellOver(cell)) letGo(cell.id);
		}
	}, [editor.requests, byId, letGo]);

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

	// A request for a cell not mounted: it comes into view, so it draws and
	// takes what waits for it.
	useEffect(() => {
		if (!reveal) return;
		for (const r of editor.requests) {
			if (byId.has(r.cellId) && !elRefs.current.has(r.cellId)) reveal(r.cellId);
		}
	}, [reveal, editor.requests, byId]);

	// -- Render ---------------------------------------------------------------

	const setEl = useCallback((id: string, el: HTMLElement | null) => {
		if (el) elRefs.current.set(id, el);
		else elRefs.current.delete(id);
	}, []);

	const selectedIds = editor.selected;
	const multi = selectedIds.length > 1;
	const editingIds = editor.editing;
	const lastId = cells.length ? cells[cells.length - 1].id : null;

	// What a cell calls back, by id: one object for the plane's life, read at
	// event time, so a cell's props stay the same while what it shows does.
	const hands = useRef<CellHands>(null as unknown as CellHands);
	hands.current = {
		pointerIn: () => {
			if (editor.selected.length > 0) patch({ selected: [], anchor: null });
		},
		setEditing: (id, on) => setEditing(id, on),
		drag: (e, id, onClick) => dragCell(e, id, onClick),
		remove: (id) => {
			remove([id]);
			deletedCells([id], planeId);
		},
		transfer: (id) => openTransfer(id),
		// A text selection dragged out of what a document draws becomes a
		// cell selection. The grip has its own drag.
		press: (e, id) => {
			const inUi = (e.target as Element).closest?.("[data-cell-ui]");
			if (inUi && editorOf(id)) startRange(e, id);
		},
		// Make room, do not make a cell. What goes here is whatever gets picked next.
		plus: (id) => openInput(id),
		plusAbove: (id) => openInput(above.get(id) ?? null),
		select: (id) => select([id]),
		// Drawn, and its markdown editor (if it has one) mounted in the same
		// commit, before this hears it: none, open for editing or not, means
		// none is coming. One mounted read-only waits.
		drawn: (id) => {
			if (markdownAt(cellUiPath(shell, slot, drawnRun(shell, slot), id)) === null) abandon(id);
		},
		consumed: (id) => {
			const source = readEditor(editorPath).requests.find(
				(r) => r.cellId === id && r.to === "source",
			);
			if (source) drop((r) => r.id === source.id);
		},
		exit: (id, dir, column) => step(id, dir, column),
		caret: (id, where, nowhere) => {
			const cell = byId.get(id);
			if (cell) caret(cell, where, nowhere);
		},
		setEl,
		over: (id) => letGo(id),
	};

	// One cell's row, and the input line under it when one is open there.
	const above = linesAbove(layout);
	const renderCell = (id: string, alone?: boolean) => {
		const cell = byId.get(id);
		if (!cell) return null;
		const selected = selectedIds.includes(cell.id);
		// An input line is showing what this cell is waiting to take, or
		// another cell still holds the markdown it will be handed (a
		// split's tail), so the cell stays out of sight until it has it
		// rather than flash empty. One that died shows its error instead,
		// and one that will never take it is let go (the exits above).
		// An editor drawn but not yet open for editing is still waiting:
		// the cell shows in the render that readies its request, and the
		// text lands in it before that render paints (../cells/focus/useFocusRouting.ts),
		// so the line hands over to the cell in place, in one frame. Until
		// then the text stays in sight where it is, in the line or in the
		// cell it is cut from, and Escape in the line lets it go.
		// Whether the cell died is its own to read (`PlaneCell`).
		const fed = editor.requests.some(
			(r) => r.cellId === cell.id && (r.line || r.markdown) && !r.ready,
		);
		return (
			<>
				<PlaneCell
					shell={shell}
					slot={slot}
					plane={planeId}
					id={cell.id}
					frame={frame}
					hidden={editor.ghost?.replace === cell.id || editor.leaving.includes(cell.id)}
					fed={fed}
					selected={selected}
					selectedStrong={selected && multi}
					editing={editingIds.includes(cell.id)}
					focusReq={editor.requests.find((r) => r.cellId === cell.id && r.to === "source") ?? null}
					dragging={dragged === cell.id}
					mark={markOn(mark, cell.id)}
					alone={alone}
					drags={can.arrange}
					removes={can.remove}
					adds={can.insert}
					addsAbove={can.insert && above.has(cell.id)}
					hands={hands}
				/>
				{can.insert && editor.ghost?.after === cell.id ? (
					<div className={docRow}>
						<Ghost {...ghostProps(cell.id, true)} />
					</div>
				) : null}
			</>
		);
	};
	const renderRow = (row: LayoutRow) =>
		row.kind === "cell" ? (
			<Fragment key={row.cell}>{renderCell(row.cell, true)}</Fragment>
		) : (
			<Strip
				key={rowKey(row)}
				row={row}
				resizable={can.arrange}
				dropAbove={mark?.kind === "strip" && mark.row === rowKey(row)}
				renderCell={(id) => renderCell(id)}
				onResize={(shares) => {
					const next = resized(layout, rowKey(row), shares);
					if (next) writes.arrange(layout, next);
				}}
			/>
		);
	return (
		// biome-ignore lint/a11y/noStaticElementInteractions: the plane is the keyboard owner in cell-selection mode
		<div
			ref={rootRef}
			tabIndex={-1}
			onKeyDown={onCellKeys}
			className={`${docColumn(width)} outline-none`}
			{...{ [LAYOUT_PLANE]: planeId }}
		>
			{can.insert && editor.ghost?.after === null ? (
				<div className={docRow}>
					<Ghost {...ghostProps(null, true)} />
				</div>
			) : null}
			{list ? list((id) => renderCell(id, true)) : layout.map(renderRow)}
			{mark?.kind === "end" ? (
				<div className={docRow}>
					<div className={`${docContentTrack} relative h-0`}>
						<span className={docDropIndicator} />
					</div>
				</div>
			) : null}
			{/* The end line is how an empty Plane is written on without hunting
			    for a control: the one add an append-only plane keeps. */}
			{/* Not while a stand-in holds the last cell's place: one line there, not two. */}
			{can.append && !(lastId && editor.ghost?.replace === lastId) ? (
				<div className={docRow}>
					<Ghost {...ghostProps(lastId, false)} hinted={hinted} />
				</div>
			) : null}
			{/* The bottom gutter, the run-off under the last cell, while View
			    keeps it. Clicking it aims at the end line when there is one. It
			    spans all three tracks: the whole width under the plane is
			    somewhere to click. */}
			{gutter ? (
				// biome-ignore lint/a11y/noStaticElementInteractions: the run-off under a document is a click target, not a control -- the keyboard reaches the same ghost by arrowing down
				<div
					className={docTail(can.append)}
					data-plane-gutter=""
					onMouseDown={(e) => {
						// mousedown and not click, and preventDefault: the caret has to
						// land in the ghost, not in the empty div that was clicked.
						if (!can.append || e.button !== 0) return;
						e.preventDefault();
						endGhost.current?.focus();
					}}
				/>
			) : null}

			{box ? <div className={docBoxSelect} style={box} /> : null}

			{can.append && slash ? (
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
				more={paged.more}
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

/** What a cell calls back on its plane, by id (`PlaneCell`). */
type CellHands = {
	pointerIn: () => void;
	setEditing: (id: string, on: boolean) => void;
	drag: (e: React.PointerEvent, id: string, onClick?: () => void) => void;
	remove: (id: string) => void;
	transfer: (id: string) => void;
	press: (e: React.PointerEvent, id: string) => void;
	plus: (id: string) => void;
	plusAbove: (id: string) => void;
	select: (id: string) => void;
	drawn: (id: string) => void;
	consumed: (id: string) => void;
	exit: NonNullable<(id: string, ...a: Parameters<NonNullable<CellFrameProps["onExit"]>>) => void>;
	caret: (id: string, ...a: Parameters<NonNullable<CellFrameProps["onCaret"]>>) => void;
	setEl: (id: string, el: HTMLElement | null) => void;
	/** The cell will never draw a markdown editor now. */
	over: (id: string) => void;
};

type PlaneCellProps = Pick<
	CellFrameProps,
	| "shell"
	| "slot"
	| "plane"
	| "id"
	| "frame"
	| "hidden"
	| "selected"
	| "selectedStrong"
	| "editing"
	| "focusReq"
	| "dragging"
	| "alone"
> & {
	/** An input line or another cell feeds it text it has not taken yet: out of sight until it has, unless it died. */
	fed: boolean;
	mark: Mark | null;
	/** What the plane's switches hand the cell: drag, delete and transfer, add below and above. */
	drags: boolean;
	removes: boolean;
	adds: boolean;
	addsAbove: boolean;
	hands: React.RefObject<CellHands>;
};

/**
 * One cell of the plane in its CellFrame. Memoized on what it shows, so a
 * write about another cell, or the plane drawing again, renders it again
 * only when its own flags moved. It reads its own facts (../cells.ts
 * `useCellFacts`): a write about the cell renders the cell, never the plane.
 * Its callbacks reach the plane through `hands` at event time.
 */
const PlaneCell = memo(function PlaneCell({
	fed,
	hidden,
	mark,
	drags,
	removes,
	adds,
	addsAbove,
	hands,
	...frame
}: PlaneCellProps) {
	const { id, slot, shell } = frame;
	const facts = useCellFacts(useDrawnRun(shell, slot), id);
	useEffect(() => {
		if (facts.over) hands.current.over(id);
	}, [facts.over, id, hands]);
	const on = useMemo(() => {
		const h = () => hands.current;
		return {
			setEl: (el: HTMLElement | null) => h().setEl(id, el),
			onPointerIn: () => h().pointerIn(),
			onSetEditing: (on: boolean) => h().setEditing(id, on),
			onDrag: (e: React.PointerEvent, onClick: () => void) => h().drag(e, id, onClick),
			onDelete: () => h().remove(id),
			onTransfer: () => h().transfer(id),
			onPress: (e: React.PointerEvent) => h().press(e, id),
			onPlus: () => h().plus(id),
			onPlusAbove: () => h().plusAbove(id),
			onSelect: () => h().select(id),
			onDrawn: () => h().drawn(id),
			onFocusConsumed: () => h().consumed(id),
			onExit: (...a: Parameters<NonNullable<CellFrameProps["onExit"]>>) => h().exit(id, ...a),
			onCaret: (...a: Parameters<NonNullable<CellFrameProps["onCaret"]>>) => h().caret(id, ...a),
		};
	}, [id, hands]);
	const marks = useMemo(() => <DropMarks mark={mark} />, [mark]);
	return (
		<CellFrame
			{...frame}
			hidden={hidden || (fed && !facts.failed)}
			marks={marks}
			setEl={on.setEl}
			onPointerIn={on.onPointerIn}
			onSetEditing={on.onSetEditing}
			onDrag={drags ? on.onDrag : undefined}
			onDelete={removes ? on.onDelete : undefined}
			onTransfer={removes ? on.onTransfer : undefined}
			onPress={on.onPress}
			onPlus={adds ? on.onPlus : undefined}
			onPlusAbove={addsAbove ? on.onPlusAbove : undefined}
			onSelect={on.onSelect}
			onDrawn={on.onDrawn}
			onFocusConsumed={on.onFocusConsumed}
			onExit={on.onExit}
			onCaret={on.onCaret}
		/>
	);
});

/** The part of a drag's mark that is drawn on cell `id`, null for none. */
function markOn(mark: Mark | null, id: string): Mark | null {
	return mark && "cell" in mark && mark.cell === id ? mark : null;
}
