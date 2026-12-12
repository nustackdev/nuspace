// The plane screen: one plane, flattened for a phone. The kit AppBar every
// screen wears on top (back, its title, + and ⋯), then its cells
// one under another at the full width, in the layout's reading
// order (a strip column by column), the order desktop's keyboard walks. No
// gutters, no grips, no strips, no `/` menu, no box select: the phone reads
// and uses a plane, it does not lay one out.
//
// The layout's areas keep their places: top and bottom stuck to the
// screen's top and bottom while body scrolls between, the left and right
// rails each a drawer off a tab at the screen's edge (./MobileRail.tsx).
// A cell's options move it to another area ("Move to", no drag).
//
// It reads the same PaneRef node desktop's pane does (../../pane/state.ts)
// and sends the same ops on it, so nothing about the server changes. A cell
// shows what it draws (./MobileCell.tsx), and its touches are its own. A
// plane without ui shows the inspector instead (../../viewer/Inspector.tsx),
// read-only: no +, no Edit cells, no restart.
// The header's + (where the plane can be written) opens the add sheet
// (./AddCellSheet.tsx), which adds at the end. Its ⋯ opens the plane's facts
// and actions (./PlaneInfoSheet.tsx), Edit cells among them. Editing cells
// (./editing.ts), a tap on a cell opens its options sheet (./CellSheet.tsx)
// with its facts, and the header turns to the mode: "Edit cells", Done on
// the right, no back (`EditHeader`). The dock is gone meanwhile.
//
// The server's scroll commands and its follow-the-end apply here as on
// desktop (../../pane/scroll.ts). `data-pane` is the plane shown, so a link
// tapped in a cell navigates this screen in place, as it would its pane.
//
// A plane deleted while it is on screen turns absent `missing`, and the
// screen leaves for home, as desktop's pane does. In a tray pane
// (../Tray.tsx, `inTray`) it leaves the tray instead, quietly.

import type { Path } from "@nustackdev/ui-core";
import { AppBar, AppBarAction, AppBarBack, pathKey } from "@nustackdev/ui-kit";
import { Ellipsis, Plus } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { usePlaneLooks } from "../../core/looks";
import { leavePlanes } from "../../core/router";
import { notifyOp } from "../../core/wire";
import {
	mobileAreaBottom,
	mobileAreaTop,
	mobilePlaneBody,
	mobilePlaneEmpty,
	mobilePlaneFill,
	mobilePlaneScroll,
	mobileScreen,
} from "../../design";
import { paneIdOf } from "../../pane/id";
import { GoHome, NotFoundBody } from "../../pane/NotFound";
import { useScroller } from "../../pane/scroll";
import {
	clearPaneCellInfo,
	markScrolled,
	panePath,
	usePaneAbsent,
	usePaneCells,
	usePaneFollow,
	usePaneHead,
	usePaneLayout,
	usePaneScroll,
	usePaneScrolled,
} from "../../pane/state";
import { ABSENT_TEXT, TITLE_FALLBACK } from "../../pane/titles";
import { ViewerSkeleton } from "../../pane/ViewerSkeleton";
import { cellUiPath } from "../../plane/cell/address";
import { areaCells, areaOf, inReadingOrder, movedTo, plainLayout } from "../../plane/layout/model";
import type { Notify, Ops } from "../../plane/ops";
import type { Area, Cell, CellSpec } from "../../plane/types";
import { deletedCells } from "../../refs/toast";
import { closeTrayPane } from "../../tray/store";
import { Inspector } from "../../viewer/Inspector";
import { openAddCell } from "../addCell";
import { AddCellSheet } from "./AddCellSheet";
import { type CellPressed, CellSheet, SourceScreen } from "./CellSheet";
import { doneEditing, useEditing } from "./editing";
import { MobileCell } from "./MobileCell";
import { MobileRail } from "./MobileRail";
import { appendCell } from "./model";
import { PlaneInfoSheet } from "./PlaneInfoSheet";

export function MobilePlane({
	stagePath,
	paneId,
	planeId,
	cellSpecs,
	active = true,
	titled = true,
	inTray = false,
}: {
	/** The ViewerRef node: the panes and every cell's ui hang under it. */
	stagePath: Path;
	/** The pane's own id (../../pane/id.ts); the plane's pane when left out. A tray brings its own. */
	paneId?: string;
	planeId: string;
	/** The registered Cells: what the + sheet lists. */
	cellSpecs: CellSpec[];
	/** Whether it is the plane on screen, the one the + adds to: a desk's other pages are not. */
	active?: boolean;
	/** Whether it wears its own header: a desk's header names its pages instead. */
	titled?: boolean;
	/** Whether it is in a tray pane (../Tray.tsx), whose plane gone leaves the tray quietly. */
	inTray?: boolean;
}) {
	const stageKey = pathKey(stagePath);
	const pane = paneId ?? paneIdOf(planeId);
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const path = useMemo(() => panePath(stagePath, pane), [stageKey, pane]);
	const head = usePaneHead(path);
	const shipped = usePaneCells(path);
	const shippedLayout = usePaneLayout(path);
	const absent = usePaneAbsent(path);
	// The inspector draws a plane without ui, read-only (../../viewer/Inspector.tsx).
	const inspected = head?.viewer === "inspector";
	const editable = !inspected && (head?.meta.editable ?? false);

	// The layout as drawn, and the cells in its reading order: the stack.
	const layout = useMemo(
		() => shippedLayout ?? plainLayout(shipped ?? []),
		[shippedLayout, shipped],
	);
	// Deleted here and not yet dropped by the server: out of sight meanwhile.
	const [leaving, setLeaving] = useState<string[]>([]);
	const cells = useMemo(
		() => (shipped ? inReadingOrder(shipped, layout).filter((c) => !leaving.includes(c.id)) : null),
		[shipped, layout, leaving],
	);

	// One ref per op, on this pane's own node: the path says the plane.
	const notify = useCallback<Notify>(
		(op, args) => notifyOp<Ops, typeof op>(path, op, args),
		[path],
	);

	// The body's scroll, as the node says.
	const viewport = useRef<HTMLDivElement | null>(null);
	const content = useRef<HTMLDivElement | null>(null);
	const onScrolled = useCallback((seq: string) => markScrolled(path, seq), [path]);
	useScroller({
		viewport,
		content,
		follow: usePaneFollow(path),
		scroll: usePaneScroll(path),
		applied: usePaneScrolled(path),
		ready: head != null && shipped != null,
		onApplied: onScrolled,
	});

	// A screen that had its plane and turns missing leaves: the plane went. A
	// tray drops it, had or not: one restored on load may name a plane gone
	// since.
	const had = useRef(false);
	useEffect(() => {
		if (head) had.current = true;
	}, [head]);
	useEffect(() => {
		if (absent !== "missing") return;
		if (inTray) closeTrayPane(pane);
		else if (had.current) leavePlanes([planeId], true);
	}, [absent, planeId, pane, inTray]);

	// The cell just added comes into view once both its id and the cell are here.
	const added = useRef<string | null>(null);
	const reveal = useCallback(() => {
		const id = added.current;
		const el = id ? content.current?.querySelector(`[data-cell="${CSS.escape(id)}"]`) : null;
		if (!el) return;
		added.current = null;
		el.scrollIntoView({ block: "nearest", behavior: "smooth" });
	}, []);

	// What the server shipped: deletes done with, an added cell in view.
	useEffect(() => {
		if (!shipped) return;
		const live = new Set(shipped.map((c) => c.id));
		setLeaving((ids) => (ids.some((id) => !live.has(id)) ? ids.filter((id) => live.has(id)) : ids));
		reveal();
	}, [shipped, reveal]);

	// Only the plane on screen is edited: a desk's other pages stay as they are.
	const editing = useEditing() === planeId && active;
	const [pressed, setPressed] = useState<CellPressed>(null);
	const [info, setInfo] = useState(false);
	const [source, setSource] = useState<string | null>(null);
	const byId = useMemo(() => new Map((shipped ?? []).map((c) => [c.id, c])), [shipped]);

	const onAdd = (spec: CellSpec) => {
		appendCell(notify, layout, spec.name, (id) => {
			added.current = id;
			reveal();
		});
	};
	const onDelete = (id: string) => {
		notify("cell.delete", { cell_id: id });
		setLeaving((ids) => [...ids, id]);
		deletedCells([id]);
	};

	const title = head?.title || TITLE_FALLBACK;

	// The cells shown in one area, in its reading order.
	const shownIn = (area: Area): Cell[] => {
		const live = new Map((cells ?? []).map((c) => [c.id, c]));
		return areaCells(layout[area]).flatMap((id) => live.get(id) ?? []);
	};
	const drawCells = (list: Cell[]) =>
		list.map((cell) => (
			<MobileCell
				key={cell.id}
				cell={cell}
				uiPath={cellUiPath(stagePath, pane, cell.id)}
				pressed={pressed?.id === cell.id}
				editing={editing}
				onOptions={() => {
					setPressed({ id: cell.id, step: "actions" });
					clearPaneCellInfo(path);
					notify("cell.info", { cell_id: cell.id });
				}}
			/>
		));
	const laidOut = !!head && !!cells && !inspected && !absent;
	const top = laidOut ? shownIn("top") : [];
	const bottom = laidOut ? shownIn("bottom") : [];
	const left = laidOut ? shownIn("left") : [];
	const right = laidOut ? shownIn("right") : [];

	return (
		<section
			className={`${mobileScreen} flex-col`}
			aria-label={absent ? planeId : title}
			data-pane={pane}
			data-focused={active ? "" : undefined}
			data-plane-screen=""
		>
			{titled && editing ? (
				<EditHeader />
			) : titled ? (
				<PlaneHeader
					planeId={planeId}
					head={head}
					absent={!!absent}
					editable={editable}
					onInfo={() => setInfo(true)}
				/>
			) : null}
			<div ref={viewport} className={mobilePlaneScroll}>
				<div
					ref={content}
					className={bottom.length ? `${mobilePlaneBody} ${mobilePlaneFill}` : mobilePlaneBody}
				>
					{absent ? (
						<NotFoundBody text={ABSENT_TEXT[absent]} action={<GoHome />} />
					) : !head || !cells ? (
						<ViewerSkeleton />
					) : inspected ? (
						<Inspector
							panePath={path}
							plane={{ plane_id: planeId, title: head.title, meta: head.meta, cells }}
						/>
					) : (
						<>
							{top.length ? (
								<div className={mobileAreaTop} data-layout-area="top">
									{drawCells(top)}
								</div>
							) : null}
							{drawCells(shownIn("body"))}
							{cells.length === 0 ? (
								<p className={mobilePlaneEmpty}>
									{editable ? "No cells yet. Tap + to add one." : "No cells on this plane."}
								</p>
							) : null}
							{bottom.length ? (
								<div className={mobileAreaBottom} data-layout-area="bottom">
									{drawCells(bottom)}
								</div>
							) : null}
						</>
					)}
				</div>
			</div>
			{left.length ? <MobileRail side="left">{drawCells(left)}</MobileRail> : null}
			{right.length ? <MobileRail side="right">{drawCells(right)}</MobileRail> : null}
			<CellSheet
				panePath={path}
				cell={pressed ? byId.get(pressed.id) : undefined}
				pressed={pressed}
				editable={editable}
				onPressed={setPressed}
				onRestart={(id) => notify("cell.restart", { cell_id: id })}
				onSource={setSource}
				onMove={
					editable
						? {
								from: (id) => areaOf(layout, id) ?? "body",
								to: (id, area) => {
									const next = movedTo(layout, id, area);
									if (next) notify("layout.set", { layout: next });
								},
							}
						: undefined
				}
				onDelete={onDelete}
			/>
			<SourceScreen
				cell={source ? byId.get(source) : undefined}
				open={source !== null}
				onClose={() => setSource(null)}
			/>
			{titled ? (
				<PlaneInfoSheet
					stagePath={stagePath}
					planeId={planeId}
					open={info}
					onClose={() => setInfo(false)}
				/>
			) : null}
			{editable && active ? <AddCellSheet cellSpecs={cellSpecs} onPick={onAdd} /> : null}
		</section>
	);
}

/**
 * The plane's header: its title, from its head once it lands, from the
 * desks' looks before; an absent plane is named by its id. On the right the
 * + where it can be written, and the ⋯.
 */
function PlaneHeader({
	planeId,
	head,
	absent,
	editable,
	onInfo,
}: {
	planeId: string;
	head: ReturnType<typeof usePaneHead>;
	absent: boolean;
	editable: boolean;
	onInfo: () => void;
}) {
	const look = usePlaneLooks(useMemo(() => [planeId], [planeId]))[planeId];
	const title = absent ? planeId : head?.title || look?.title || TITLE_FALLBACK;
	const live = !!head && !absent;
	return (
		<AppBar
			start={<AppBarBack />}
			title={title}
			actions={
				live ? (
					<>
						{editable ? <AddCellButton /> : null}
						<InfoButton onClick={onInfo} />
					</>
				) : null
			}
		/>
	);
}

/**
 * The header while cells are edited, a plane's or a desk's: what the mode is,
 * what a tap does now, and Done to leave it. No back: Done is the way out,
 * and the system back leaves it too.
 */
export function EditHeader() {
	return (
		<AppBar
			title="Edit cells"
			subtitle="Tap a cell for its options"
			actions={<AppBarAction label="Done" onClick={doneEditing} data-edit-done="" />}
		/>
	);
}

/** The + that opens the add cell sheet (./AddCellSheet.tsx). */
function AddCellButton() {
	return <AppBarAction label="Add cell" icon={<Plus />} data-add-cell="" onClick={openAddCell} />;
}

/** The ⋯ that opens a plane's facts and actions (./PlaneInfoSheet.tsx). */
export function InfoButton({ onClick }: { onClick: () => void }) {
	return (
		<AppBarAction label="Plane info" icon={<Ellipsis />} data-plane-info="" onClick={onClick} />
	);
}
