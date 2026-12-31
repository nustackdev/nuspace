// A Page as a document you write in: the composition root of its editor. It
// builds the Page's one api (./api.ts) out of the concern folders, draws each
// Block in its frame, and routes intents (./intents.ts):
//
//   structure/   create, the one way to remove, and moving rows by key
//   layout/      the rows and strips, resizing them, and dragging Blocks
//   move/        picking another Page for a Block
//   selection/   the keyboard of selected Blocks, box and range select
//   focus/       focus requests, navigation, the Blocks' markdown editors
//   input/       the input lines and the `/` menu
//   sugar/       the sets of rules bound to a class, the only class-aware code
//   viewport/    its scroll and size, for its program, and how it follows its end
//
// What the Page says (./ref.ts) decides what is there at all, also as it changes:
//
//   can.arrange   dragging, moving by key and wider columns, and with `can.sides`
//                 a drop beside a Block. Without it the grip is the menu alone
//   can.insert    lines between Blocks, the `+`, the prose split
//   can.append    the line at the end, all that is left with the arrangement off
//   can.remove    deleting, the prose merge, and taking a Block to another Page
//
// The core is kind-blind and works with no sugar at all: the input line opens
// the menu, Blocks are made, selected and removed. A markdown editor is found
// through nu-ui by the address of the Block's Run and talks back only in
// intents, so nothing here reads an editor's DOM or moves its caret from
// outside.

import { type Path, pathKey, useListProp, useStringProp } from "@nustackdev/nu-ui";
import { markdownAt } from "@nustackdev/nu-ui/nodes";
import { cn, SKELETON_DELAY_MS, useAfter } from "@softstone/ui";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRecipes } from "../core/recipes";
import { showsBesides } from "../core/router";
import { type Crumb, emitPage, emitSidebar, type Row } from "../core/wire";
import {
	docBoxSelect,
	docColumn,
	docContentTrack,
	docDropIndicator,
	docRow,
	docTail,
} from "../design";
import type { PageApi, PageModel } from "./api";
import { BlockFrame, type BlockHands } from "./BlockFrame";
import { useBlocks } from "./blocks";
import { keyboardBusy } from "./focus/focusable";
import { useCaret } from "./focus/useCaret";
import { useEditors } from "./focus/useEditors";
import { useFocusRouting } from "./focus/useFocusRouting";
import { Ghost } from "./input/Ghost";
import { SlashMenu } from "./input/SlashMenu";
import { useGhosts } from "./input/useGhosts";
import { useSlash } from "./input/useSlash";
import { type InputIntent, inputHint, type Router, router, writerOf } from "./intents";
import { List } from "./List";
import { type Mark, startDrag, useDragged, useDragMark, useDropOn } from "./layout/drag";
import {
	type DrawnRow,
	drawnRows,
	linesAbove,
	readingOrder,
	resized,
	rowKey,
} from "./layout/model";
import { Strip } from "./layout/Strip";
import { MovePicker } from "./move/MovePicker";
import { usePageKind } from "./ref";
import { useBlockKeys } from "./selection/useBlockKeys";
import { useBoxSelect } from "./selection/useBoxSelect";
import {
	type EditorPatch,
	type InputLine,
	patchEditor,
	pruneEditor,
	readEditor,
	useEditorState,
} from "./state";
import { useStructure } from "./structure/useStructure";
import { SUGARS } from "./sugar";
import { useViewport } from "./viewport/useViewport";
import { toBlock } from "./viewport/virtualize";
import { place } from "./writes";

export function Page({ path, layout }: { path: Path; layout: readonly Row[] }) {
	const ids = useMemo(() => readingOrder(layout), [layout]);
	// Each row keeps the key it was drawn with.
	const drawn = useRef<DrawnRow[]>([]);
	const drawnNow = useMemo(() => {
		drawn.current = drawnRows(layout, drawn.current);
		return drawn.current;
	}, [layout]);
	const recipes = useRecipes("is_block");
	const blocks = useBlocks(path, ids);
	const editor = useEditorState(path);
	const cell = useStringProp(path, "cell");
	const kind = usePageKind(path);
	const { arrangement, can, view } = kind;
	const onScroller = useViewport(path, drawnNow, kind);
	const key = pathKey(path);
	// The end line's hint at rest, once the Page has stayed empty a moment, so
	// Blocks landing just after it opens never flash it.
	const hinted = useAfter(blocks.length === 0, SKELETON_DELAY_MS);

	// -- What the hooks share

	const rootRef = useRef<HTMLDivElement | null>(null);
	const elRefs = useRef(new Map<string, HTMLElement>());
	const endGhost = useRef<HTMLInputElement | null>(null);
	const summonedGhost = useRef<HTMLInputElement | null>(null);
	const index = useCallback((id: string) => blocks.findIndex((b) => b.id === id), [blocks]);
	const editorOf = useCallback(
		(id: string) => {
			const block = blocks.find((b) => b.id === id);
			return block ? (markdownAt(block.path)?.handle ?? null) : null;
		},
		[blocks],
	);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const patch = useCallback((p: EditorPatch) => patchEditor(path, p), [key]);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const read = useCallback(() => readEditor(path), [key]);
	const { handle, viewport: scroller } = onScroller;
	const reveal = useCallback(
		(id: string) => {
			const show = () => elRefs.current.get(id)?.scrollIntoView({ block: "nearest" });
			if (elRefs.current.has(id)) show();
			else if (scroller.current)
				toBlock(handle.current, drawn.current, scroller.current, id, { align: "nearest" }, show);
		},
		[handle, scroller],
	);
	const model: PageModel = {
		blocks,
		layout,
		arrangement,
		can,
		editor,
		patch,
		read,
		index,
		editorOf,
		rootRef,
		elRefs,
		reveal,
		endGhost,
		summonedGhost,
	};

	const routing = useFocusRouting(model);
	const { abandon, beside, focus, registered, release, select, step } = routing;
	const structure = useStructure(path, model, routing);
	const { create, remove, discard, withdraw } = structure;
	const onBlockKeys = useBlockKeys(model, routing, structure);
	const { box, startBox, startRange } = useBoxSelect(model);
	const caret = useCaret(model, focus);
	const { rows, pickSlash, slashKey, moveSlash } = useSlash(model, recipes, structure);

	// -- Intents

	// Heard at event time, they reach this render's routing through a ref.
	const intents = useRef<{ router: Router; line: (l: InputLine) => PageApi } | null>(null);
	const route = useCallback((after: string | null, i: InputIntent, l: InputLine) => {
		const now = intents.current;
		return now ? now.router.input(after, i, now.line(l)) : false;
	}, []);
	const { ghostProps, openInput, standIn, putAway } = useGhosts(model, {
		...routing,
		slashKey,
		route,
		hint: can.append ? inputHint(SUGARS, recipes) : undefined,
	});
	const api: PageApi = {
		can,
		blocks,
		index,
		editor: editorOf,
		writer: (cls) => writerOf(recipes, cls),
		beside,
		create,
		remove,
		withdraw,
		focus,
		select,
		openInput,
		standIn,
	};
	intents.current = {
		router: router({ sugars: SUGARS, recipes, api, step }),
		// What a sugar gets for an intent from an input line: the same api, with
		// a create that asks for focus fed by that line until it lands, so the
		// keys typed meanwhile stay in the line and go along with the request,
		// and a focus that takes a summoned line away as the caret leaves it.
		line: (l) => ({
			...api,
			create: (at, recipe, want) => create(at, recipe, want, want && l),
			focus: (target) => {
				if (l === "summoned") patch({ ghost: null });
				focus(target);
			},
		}),
	};
	useEditors(path, blocks, {
		intent: (block, i) => intents.current?.router.editor(block, i) ?? false,
		registered,
		vanished: abandon,
	});

	// -- What comes and goes

	const held = useRef(ids);
	useEffect(() => {
		const left = new Set(held.current.filter((id) => !ids.includes(id)));
		held.current = ids;
		if (left.size) patch((e) => pruneEditor(e, left));
	}, [ids, patch]);

	// A Block whose Run ended draws no editor any more: what waits for one is
	// let go. Here when the request comes, by the Block itself when it ends.
	useEffect(() => {
		for (const { block } of editor.requests) {
			if (blocks[index(block)]?.over && !editorOf(block)) abandon(block);
		}
	}, [editor.requests, blocks, index, editorOf, abandon]);

	// A request for a Block not mounted: it comes into view, so it draws and
	// takes what waits for it.
	useEffect(() => {
		for (const { block } of editor.requests) {
			if (index(block) >= 0 && !elRefs.current.has(block)) reveal(block);
		}
	}, [editor.requests, index, reveal]);

	// An empty Page opens with the caret in its end line, so a new one is typed
	// into at once. Not beside another one that the person is on, and a dialog or a
	// field being typed in keeps the keyboard.
	// biome-ignore lint/correctness/useExhaustiveDependencies: on open, never again
	useEffect(() => {
		const beside = showsBesides(cell);
		if (ids.length === 0 && !beside && !keyboardBusy()) endGhost.current?.focus();
	}, []);

	// -- Dragging

	const trail = useListProp<Crumb>(path, "trail");
	const mark = useDragMark(cell);
	const dragged = useDragged();
	useDropOn(rootRef, {
		page: cell,
		above: trail.map((c) => c.id),
		layout,
		can,
		onDrop: (rows, { block }) => place(path, arrangement, rows, [block]),
	});
	const moveTo = (block: string, into: string) =>
		emitSidebar("cell.move", { cell: block, into, before: "" });
	/** The Block that another Page is picked for. */
	const [moving, setMoving] = useState<string | null>(null);

	// -- Drawing

	const above = useMemo(() => linesAbove(layout), [layout]);
	const hands = useRef<BlockHands>(null as unknown as BlockHands);
	hands.current = {
		setEl: (id, el) => {
			if (el) elRefs.current.set(id, el);
			else elRefs.current.delete(id);
		},
		pressed: () => patch((e) => (e.selected.length ? { selected: [], anchor: null } : {})),
		range: (e, id) => {
			if (editorOf(id)) startRange(e, id);
		},
		grip: (e, id, onClick) =>
			startDrag(
				e,
				{ page: cell, block: id, leaves: can.remove },
				{
					onMove: (into) => moveTo(id, into),
					// The one that is dragged is the one selected. The caret leaves, so what was typed is saved.
					onStart: () => select([id]),
					onClick,
				},
			),
		caret,
		// No editor there, open for editing or not: none is coming.
		drawn: (id) => {
			const block = blocks[index(id)];
			if (block && markdownAt(block.path) === null) abandon(id);
		},
		over: (id) => {
			if (!editorOf(id)) abandon(id);
		},
		plus: (id) => openInput(id),
		plusAbove: (id) => openInput(above.get(id) ?? null),
		restart: (id) => emitPage(path, "block.restart", { block: id }),
		remove: (id) => discard([id]),
		move: setMoving,
		select: (id) => select([id]),
	};

	const byId = useMemo(() => new Map(blocks.map((b) => [b.id, b])), [blocks]);
	const { ghost, selected, leaving, requests, slash } = editor;
	const last = ids.at(-1) ?? null;
	const summoned = (after: string | null) =>
		can.insert && ghost?.after === after ? (
			<div className={docRow}>
				<Ghost {...ghostProps(after, true)} />
			</div>
		) : null;

	/** A Block, and the input line under it when one is open there. */
	const renderBlock = (id: string, ownRow: boolean) => (
		<>
			<BlockFrame
				id={id}
				path={byId.get(id)?.path ?? path}
				hidden={ghost?.replace === id || leaving.includes(id)}
				// Text on its way to it stays in sight where it is, in the line
				// or in the Block it is cut from, and shows here in the render
				// that readies the request.
				fed={requests.some((r) => r.block === id && (r.line || r.markdown) && !r.ready)}
				selected={selected.includes(id)}
				alone={selected.length === 1 && selected[0] === id}
				ownRow={ownRow}
				mark={markOn(mark, id)}
				dragged={dragged === id}
				frame={view.frame}
				drags={can.arrange}
				adds={can.insert}
				addsAbove={can.insert && above.has(id)}
				removes={can.remove}
				hands={hands}
			/>
			{summoned(id)}
		</>
	);

	return (
		// The whole Viewer, its frame at the top and bottom too: a press off the
		// Blocks starts a box selection anywhere in it.
		// biome-ignore lint/a11y/noStaticElementInteractions: the Page is the keyboard owner while Blocks are selected
		<div
			ref={rootRef}
			tabIndex={-1}
			data-page=""
			onKeyDown={onBlockKeys}
			onPointerDown={(e) => {
				// A menu is drawn elsewhere, but React hands its presses up here.
				if (!e.currentTarget.contains(e.target as Node)) return;
				release();
				startBox(e);
			}}
			className="-my-doc-pad-y flex flex-1 flex-col py-doc-pad-y outline-none"
		>
			<div className={cn(docColumn(view.width), "flex-1")}>
				{summoned(null)}
				<List rows={drawnNow} {...onScroller}>
					{(drawn) => {
						const { row, strip } = drawn;
						if (row.kind === "block" && !strip) return renderBlock(row.block, true);
						return (
							<Strip
								drawn={drawn}
								bare={view.frame === "bare"}
								resizable={can.arrange}
								dropAbove={mark?.kind === "strip" && mark.row === rowKey(row)}
								renderBlock={(id) => renderBlock(id, row.kind === "block")}
								onResize={(shares) => {
									const rows = resized(layout, rowKey(row), shares);
									if (rows) place(path, arrangement, rows, []);
								}}
							/>
						);
					}}
				</List>
				{mark?.kind === "end" ? (
					<div className={docRow}>
						<div className={cn(docContentTrack, "relative h-0")}>
							<span className={docDropIndicator} />
						</div>
					</div>
				) : null}
				{/* Not while a stand-in holds the last Block's place: one line there, not two. */}
				{!can.append || (last && ghost?.replace === last) ? null : (
					<div className={docRow}>
						<Ghost {...ghostProps(last, false)} hinted={hinted} />
					</div>
				)}
				{/* The run-off under the last Block: a click on it aims at the end line. */}
				{view.gutter ? (
					// biome-ignore lint/a11y/noStaticElementInteractions: a click target, not a control: the keyboard reaches the same line by arrowing down
					<div
						className={docTail(can.append)}
						data-page-tail=""
						onMouseDown={(e) => {
							// mousedown and not click, and preventDefault: the caret has to
							// land in the line, not in the empty div that was clicked.
							if (!can.append || e.button !== 0) return;
							e.preventDefault();
							endGhost.current?.focus();
						}}
					/>
				) : null}
			</div>
			{box ? <div className={docBoxSelect} style={box} /> : null}
			{can.append && slash ? (
				<SlashMenu
					slash={slash}
					recipes={recipes}
					rows={rows}
					onPick={pickSlash}
					onMove={moveSlash}
					onClose={putAway}
				/>
			) : null}
			<MovePicker
				block={moving}
				onPick={(into) => moving && moveTo(moving, into)}
				onClose={(picked) => {
					// Put away it is still selected, so its keys work straight after.
					if (!picked && moving) select([moving]);
					setMoving(null);
				}}
			/>
		</div>
	);
}

/** The part of a drag's mark that is drawn on Block `id`, null for none. */
function markOn(mark: Mark | null, id: string): Mark | null {
	return mark && "block" in mark && mark.block === id ? mark : null;
}
