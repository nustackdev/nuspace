// The plane screen: one plane, flattened for a phone. The kit AppBar every
// screen wears on top (back, its title, + and ⋯), then its cells
// one under another at the full width, in the layout's reading
// order (a strip column by column), the order desktop's keyboard walks. No
// gutters, no grips, no strips, no `/` menu, no box select: the phone reads
// and uses a plane, it does not lay one out.
//
// It reads the same PaneRef node desktop's pane does (../../pane/state.ts)
// and sends the same ops on it, so nothing about the server changes. A cell
// shows what it draws (./MobileCell.tsx), and its touches are its own. A
// plane without ui shows the inspector instead (../../viewer/Inspector.tsx),
// read-only: no +, no Edit cells, no restart.
// The header's + (where the plane can be written) opens the add menu
// (./AddCellMenu.tsx), which adds at the end. Its ⋯ opens the plane menu
// (./PlaneMenu.tsx), Edit cells among its rows. Editing cells (./editing.ts),
// a tap on a cell opens its options (./CellMenu.tsx) with its facts, and the
// header turns to the mode: "Edit cells", Done on the right, no back
// (`EditHeader`). The dock is gone meanwhile. Every menu is a kit menu, which
// the kit draws as a bottom sheet on the phone.
//
// The server's scroll commands and its follow-the-end apply here as on
// desktop (../../pane/scroll.ts). `data-pane` is the plane shown, so a link
// tapped in a cell navigates this screen in place, as it would its pane.
//
// A plane deleted while it is on screen turns absent `missing`, and the
// screen leaves for home, as desktop's pane does.

import type { Path } from "@nustackdev/ui-core";
import { pathKey } from "@nustackdev/ui-kit";
import { AppBar, AppBarAction, AppBarBack } from "@nustackdev/ui-kit/touch";
import { Ellipsis, Plus } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { usePlaneLooks } from "../../core/looks";
import { leavePlanes } from "../../core/router";
import { notifyOp } from "../../core/wire";
import { mobilePlaneBody, mobilePlaneEmpty, mobilePlaneScroll, mobileScreen } from "../../design";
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
import { inReadingOrder, plainLayout } from "../../plane/layout/model";
import type { Notify, Ops } from "../../plane/ops";
import type { CellSpec } from "../../plane/types";
import { deletedCells } from "../../refs/toast";
import { Inspector } from "../../viewer/Inspector";
import { openAddCell } from "../addCell";
import { AddCellMenu } from "./AddCellMenu";
import { CellMenu, openSource, SourceScreen } from "./CellMenu";
import { doneEditing, useEditing } from "./editing";
import { MobileCell } from "./MobileCell";
import { appendCell } from "./model";
import { PlaneMenu } from "./PlaneMenu";

export function MobilePlane({
	stagePath,
	planeId,
	cellSpecs,
	active = true,
	titled = true,
}: {
	/** The ViewerRef node: the panes and every cell's ui hang under it. */
	stagePath: Path;
	planeId: string;
	/** The registered Cells: what the + menu lists. */
	cellSpecs: CellSpec[];
	/** Whether it is the plane on screen, the one the + adds to: a desk's other pages are not. */
	active?: boolean;
	/** Whether it wears its own header: a desk's header names its pages instead. */
	titled?: boolean;
}) {
	const stageKey = pathKey(stagePath);
	const pane = paneIdOf(planeId);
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

	// A screen that had its plane and turns missing leaves: the plane went.
	const had = useRef(false);
	useEffect(() => {
		if (head) had.current = true;
	}, [head]);
	useEffect(() => {
		if (absent === "missing" && had.current) leavePlanes([planeId], true);
	}, [absent, planeId]);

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
	const [pressed, setPressed] = useState<string | null>(null);
	const [menu, setMenu] = useState(false);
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
					onMenu={() => setMenu(true)}
				/>
			) : null}
			<div ref={viewport} className={mobilePlaneScroll}>
				<div ref={content} className={mobilePlaneBody}>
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
							{cells.map((cell) => (
								<MobileCell
									key={cell.id}
									cell={cell}
									uiPath={cellUiPath(stagePath, pane, cell.id)}
									pressed={pressed === cell.id}
									editing={editing}
									onOptions={() => {
										setPressed(cell.id);
										clearPaneCellInfo(path);
										notify("cell.info", { cell_id: cell.id });
									}}
								/>
							))}
							{cells.length === 0 ? (
								<p className={mobilePlaneEmpty}>
									{editable ? "No cells yet. Tap + to add one." : "No cells on this plane."}
								</p>
							) : null}
						</>
					)}
				</div>
			</div>
			<CellMenu
				panePath={path}
				cell={pressed ? byId.get(pressed) : undefined}
				editable={editable}
				onClose={() => setPressed(null)}
				onRestart={(id) => notify("cell.restart", { cell_id: id })}
				onSource={(id) => {
					setSource(id);
					openSource();
				}}
				onDelete={onDelete}
			/>
			{active ? <SourceScreen cell={source ? byId.get(source) : undefined} /> : null}
			{titled ? (
				<PlaneMenu
					stagePath={stagePath}
					planeId={planeId}
					place="solo"
					open={menu}
					onOpenChange={setMenu}
				/>
			) : null}
			{editable && active ? <AddCellMenu cellSpecs={cellSpecs} onPick={onAdd} /> : null}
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
	onMenu,
}: {
	planeId: string;
	head: ReturnType<typeof usePaneHead>;
	absent: boolean;
	editable: boolean;
	onMenu: () => void;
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
						<MenuButton onClick={onMenu} />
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

/** The + that opens the add cell menu (./AddCellMenu.tsx). */
function AddCellButton() {
	return <AppBarAction label="Add cell" icon={<Plus />} data-add-cell="" onClick={openAddCell} />;
}

/** The ⋯ that opens a plane's menu (./PlaneMenu.tsx). */
export function MenuButton({ onClick }: { onClick: () => void }) {
	return (
		<AppBarAction
			label="Plane menu"
			icon={<Ellipsis />}
			data-plane-menu-button=""
			onClick={onClick}
		/>
	);
}
