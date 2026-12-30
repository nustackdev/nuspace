// One desk: a section with its name as the title.
//
// A click on the title folds it, opens nothing, and it is never selected. On
// hover it has Rename, in its place, and Delete, with an Undo. A window that
// shows the desk goes on to what it showed before. The title drags the desk
// above or under another, and takes a drop: at the end of the desk, or at the
// top from its bottom edge, once rested on.
//
// An empty desk has one row, "Add or drop a page": a click makes a new Page
// and puts it here. Otherwise it has its rows (./folders.ts), and under the
// last one the space that is the end of the desk. The box around the rows takes
// the drops, for the row that is under the pointer. The marks are the tree's
// (./DropMarks.tsx).

import type { Props } from "@nustackdev/ui-core";
import { cn, toast } from "@nustackdev/ui-kit";
import { Pen, X } from "lucide-react";
import type * as React from "react";
import { openAddPage } from "../core/addPage";
import { changeDesk, deleteDesk, deskOrder, knownDesks, moveDesk, writeDesks } from "../core/desks";
import { openItem } from "../core/router";
import { ROOT } from "../core/wire";
import {
	sidebarDragging,
	sidebarDropGap,
	sidebarDropInto,
	sidebarDropQuiet,
	sidebarDropRefused,
	sidebarDropTail,
	sidebarDropZone,
	sidebarRowWrap,
} from "../design";
import type { Target } from "../desk/dnd";
import * as M from "../desk/model";
import { setDragChip } from "../drag/chip";
import type { Payload } from "../drag/payload";
import { ActionRow } from "./ActionRow";
import type { Folder } from "./DeskFolders";
import { DeskRow } from "./DeskRows";
import { DropHint, DropLine } from "./DropMarks";
import { bandAt, DROP_ROW, DROP_TAIL, edgeHolds, type Hint, rowAt } from "./drag";
import {
	emptyKey,
	type FolderRow,
	folderKey,
	type Mark,
	rowAim,
	setFolded,
	titleTarget,
} from "./folders";
import { SectionAction, SidebarSection } from "./SidebarSection";

/** What a drag event is over: a row or the title of a desk (`key` null), and the drop there. Or no row of `keep`. */
export type Hit =
	| { desk: string; key: string | null; target: Target; mark: Mark }
	| { keep: string };

/** Where a drag is aimed in the folders, and what it says. */
export type Aimed = Exclude<Hit, { keep: string }> & { hint: Hint };

/** What puts the desks in order: which one is dragged by its title, and where it would land. */
type Order = {
	moving: string | null;
	edge: "before" | "after" | null;
	onStart: () => void;
	onAim: (edge: "before" | "after") => void;
	onDrop: (dragged: string, edge: "before" | "after") => void;
};

const ringOf = (aim: Aimed) => (aim.hint.icon === "refused" ? sidebarDropRefused : sidebarDropInto);

/** Whether the pointer is in the first half of an element, along `x` or `y`. */
function inFirstHalf(el: Element, at: number, axis: "x" | "y"): boolean {
	const { left, top, width, height } = el.getBoundingClientRect();
	return axis === "x" ? at < left + width / 2 : at < top + height / 2;
}

function removeDesk(id: string): void {
	const desk = knownDesks()?.[id];
	if (!desk) return;
	const order = deskOrder();
	const next = order[order.indexOf(id) + 1] ?? "";
	deleteDesk(id);
	toast({
		title: `${M.deskLabel(desk.name)} deleted`,
		action: {
			label: "Undo",
			onClick: () => {
				writeDesks({ [id]: desk });
				moveDesk(id, next);
			},
		},
	});
}

/** Make a Page at the top of the space, put it on the desk, and go there. */
function addHere(id: string): void {
	openAddPage(ROOT, (page) => {
		const desk = knownDesks()?.[id];
		if (!desk) return;
		const item = M.mintItemId(desk);
		const original = { cell: page, params: {} };
		changeDesk(id, (d) => M.addItem(d, { id: item, kind: "cell", original }, d.items.length));
		openItem(id, item);
	});
}

/** What a row is dragged as, null for a column, which isn't. */
function payloadOf(desk: string, row: FolderRow): Payload | null {
	if (row.kind === "column") return null;
	return row.kind === "pane"
		? { kind: "pane", desk, item: row.item, cell: row.cell }
		: { kind: "item", desk, item: row.item };
}

export function DeskFolder({
	folder,
	cells,
	selected,
	aim,
	lifted,
	renaming,
	onRenaming,
	order,
	dropOnto,
	dragOf,
	settled,
}: {
	folder: Folder;
	cells: Props;
	selected: string | null;
	/** Where a drag is aimed, when that is in here. */
	aim: Aimed | null;
	/** The key of the row that is dragged. */
	lifted: string | null;
	renaming: boolean;
	onRenaming: (on: boolean) => void;
	order: Order;
	dropOnto: (
		at: (e: React.DragEvent<HTMLElement>) => Hit,
	) => Required<Pick<React.HTMLAttributes<HTMLElement>, "onDragOver" | "onDrop">>;
	dragOf: (key: string, payload: Payload) => React.HTMLAttributes<HTMLDivElement>;
	/** Whether the pointer has rested on a row (./drag.ts `useSettle`). */
	settled: (key: string) => boolean;
}) {
	const { id, desk, folded, rows } = folder;
	const name = M.deskLabel(desk.name);
	const end = titleTarget(id);

	// After a row and before the next one are the same gap.
	const aimed = aim?.key ? rows.findIndex((r) => r.key === aim.key) : -1;
	const line =
		aim && !aim.mark.ring && aimed >= 0
			? {
					gap: aimed + (aim.mark.edge === "after" ? 1 : 0),
					depth: aim.mark.depth,
					hint: aim.hint,
				}
			: null;
	const gap = line?.gap ?? null;

	const onTitle = dropOnto((e) => {
		const box = e.currentTarget.getBoundingClientRect();
		const low = bandAt(e.clientY - box.top, box.height) === "after";
		const first = rows[0];
		if (first && edgeHolds(low ? "after" : "into", -1, settled(folderKey(id)), gap) === "after")
			return { desk: id, key: first.key, ...rowAim(id, first, "before", "left") };
		return { desk: id, key: null, target: end, mark: { ring: true } };
	});

	const onRows = dropOnto((e) => {
		const last = rows.at(-1);
		if (last && (e.target as Element).closest?.(`[${DROP_TAIL}]`))
			return {
				desk: id,
				key: last.key,
				target: end,
				mark: { ring: false, edge: "after", depth: 0 },
			};
		const hit = rowAt(e, e.currentTarget);
		const i = rows.findIndex((r) => r.key === hit?.id);
		const row = rows[i];
		if (!hit || !row) return { keep: id };
		const band = edgeHolds(bandAt(hit.y, hit.height), i, settled(row.key), gap);
		const side = inFirstHalf(e.currentTarget, e.clientX, "x") ? "left" : "right";
		return { desk: id, key: row.key, ...rowAim(id, row, band, side) };
	});

	const edgeAt = (e: React.DragEvent) =>
		inFirstHalf(e.currentTarget, e.clientY, "y") ? "before" : "after";
	const titleAim = aim?.key === null ? aim : null;
	const titleLine: React.HTMLAttributes<HTMLDivElement> = {
		draggable: !renaming,
		onDragStart: (e) => {
			setDragChip(e);
			e.dataTransfer.effectAllowed = "move";
			// Nobody reads it, but some browsers drag nothing that carries nothing.
			e.dataTransfer.setData("application/x-nuspace-desk", id);
			order.onStart();
		},
		onDragOver: (e) => {
			if (!order.moving) return onTitle.onDragOver(e);
			if (order.moving === id) return;
			e.preventDefault();
			order.onAim(edgeAt(e));
		},
		onDrop: (e) => {
			if (!order.moving) return onTitle.onDrop(e);
			e.preventDefault();
			if (order.moving !== id) order.onDrop(order.moving, edgeAt(e));
		},
		className: cn(titleAim && ringOf(titleAim), order.moving === id && sidebarDragging),
	};

	const empty = emptyKey(id);
	return (
		<SidebarSection
			label={name}
			title={{
				folded,
				onFoldedChange: (next) => setFolded(folderKey(id), next),
				line: titleLine,
				mark: (
					<>
						{order.edge ? (
							<span
								aria-hidden="true"
								data-desk-line={order.edge}
								className={cn(sidebarDropGap(order.edge), "left-0")}
							/>
						) : null}
						{titleAim ? <DropHint hint={titleAim.hint} at /> : null}
					</>
				),
				rename: renaming
					? {
							onCommit: (value) => {
								onRenaming(false);
								if (value.trim()) changeDesk(id, (d) => M.rename(d, value.trim()));
							},
							onCancel: () => onRenaming(false),
						}
					: null,
				actions: (
					<>
						<SectionAction label={`Rename ${name}`} tip="Rename" onClick={() => onRenaming(true)}>
							<Pen />
						</SectionAction>
						<SectionAction label={`Delete ${name}`} tip="Delete" onClick={() => removeDesk(id)}>
							<X />
						</SectionAction>
					</>
				),
			}}
		>
			{rows.length ? (
				<div role="none" className={sidebarDropZone} {...onRows}>
					{rows.map((row, i) => {
						const ring = aim?.key === row.key && aim.mark.ring ? aim : null;
						const payload = payloadOf(id, row);
						// On the gap above a row, or under the last.
						const last = i === rows.length - 1 && gap === rows.length;
						const edge = gap === i ? "before" : last ? "after" : null;
						return (
							<div
								key={row.key}
								role="none"
								className={cn(sidebarRowWrap, (gap === i || gap === i + 1) && sidebarDropQuiet)}
								{...{ [DROP_ROW]: row.key }}
							>
								<DeskRow
									desk={id}
									row={row}
									next={rows[i + 1]}
									cells={cells}
									selected={row.key === selected}
									drag={payload ? dragOf(row.key, payload) : undefined}
									className={cn(ring && ringOf(ring), lifted === row.key && sidebarDragging)}
								/>
								{ring ? <DropHint hint={ring.hint} at /> : null}
								{edge && line ? <DropLine edge={edge} depth={line.depth} hint={line.hint} /> : null}
							</div>
						);
					})}
					{/* Under the last row: a drop here goes to the end of the desk. */}
					<div className={sidebarDropTail} {...{ [DROP_TAIL]: "" }} />
				</div>
			) : (
				<div role="none" className={sidebarRowWrap}>
					<ActionRow
						rowKey={empty}
						label="Add or drop a page"
						onClick={() => addHere(id)}
						className={aim?.key === empty ? ringOf(aim) : undefined}
						drop={dropOnto(() => ({ desk: id, key: empty, target: end, mark: { ring: true } }))}
					/>
					{aim?.key === empty ? <DropHint hint={aim.hint} at /> : null}
				</div>
			)}
		</SidebarSection>
	);
}
