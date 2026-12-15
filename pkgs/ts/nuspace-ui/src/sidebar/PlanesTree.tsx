// The Planes tree: every plane that draws, by parent, in sibling order, each
// a `SidebarRow` at its depth. The role planes are the nav section's, so the
// tree leaves them out (./nav.ts) and draws their children in their place.
//
// ## The interaction model
//
// Two affordances, two jobs, no overlap:
//
//   * **the row navigates and reveals.** It is a link (./links.ts: plain
//     opens the plane full, its tray window closed if it had one; Cmd to a
//     browser tab). Its menu's Open does the same. A click never edits a
//     desk. Opening a plane that has children shows them. It never hides
//     them: a click that sometimes opens and sometimes closes is a click you
//     cannot predict.
//   * **the chevron only folds.** It toggles both ways and never navigates.
//     It shows in the icon's place while the row is hovered (the swap is CSS,
//     design/sidebar.ts). Every plane folds, leaf or not; an open leaf shows
//     "No planes inside".
//
// The lazy tree: opening a branch tells the server (`plane.expand`), which
// ships its children; closing one tells it too (./Sidebar.tsx).
//
// A row's trailing hover actions are `+` (add a plane inside) and its `...`,
// the plane's menu (every pane menu shares it, ../menu/PlaneMenuItems.tsx),
// also on a right-click. With no pane, its head is what the row knows (icon,
// name, path, id) under the plane's facts, asked of the sidebar as the menu
// opens (`plane.info`), and it has no run or view group. A double click, the menu's Rename...
// and Change icon... open the plane dialog (../menu/PlaneDialog.tsx), which
// sends the sidebar's own ops and hands the keyboard back to the row. The
// selected row is the solo plane's; on a desk item no tree row is selected.
// Drag and drop is ./drag.ts; this draws its marks (./DropMarks.tsx): the
// line on a gap between rows, the ring on a row. A row also drags onto a desk folder
// or the stage, as a plane.
//
// A cell dragged off a pane lands on a row too (../plane/arrangement/layout/drag.ts,
// `PLANE_ROW`): it goes to the end of that plane. The row rings as a tree
// drop would, "Move here", or refused when the plane takes no cell from it.
//
// The rows are flat siblings, never nested in each other's DOM, so a row's
// `group/row` hover is its own.

import {
	Button,
	cn,
	DropdownMenu,
	DropdownMenuContent,
	DropdownMenuTrigger,
	EmptyState,
	IconButton,
	Shortcut,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@nustackdev/ui-kit";
import { ChevronRight, Ellipsis, Plus } from "lucide-react";
import type * as React from "react";
import { useCallback, useRef, useState } from "react";
import { hrefFor } from "../core/router";
import {
	planeMenu,
	sidebarChevron,
	sidebarDragging,
	sidebarDropInto,
	sidebarDropQuiet,
	sidebarDropRefused,
	sidebarDropTail,
	sidebarDropZone,
	sidebarIcon,
	sidebarIndent,
	sidebarNoPlanes,
	sidebarRowAction,
	sidebarRowWrap,
	sidebarTooltipHint,
	sidebarTwisty,
} from "../design";
import { DESKTOP_MOVES } from "../desk/open";
import { NodeIcon } from "../icon/NodeIcon";
import { openPlaneDialog, type PlaneEdit } from "../menu/dialog";
import { PlaneMenuItems, type PlaneMenuProps } from "../menu/PlaneMenuItems";
import { contextParts, dropdownParts } from "../menu/parts";
import { PLANE_ROW, useSidebarAim } from "../plane/arrangement/layout/drag";
import { renameNode, setNodeIcon } from "../space/ref";
import { useBranchMore } from "../space/store";
import { NEW_INSIDE_KEYS, openAddPlane } from "./add";
import { DropHint, DropLine } from "./DropMarks";
import { DROP_ROW, DROP_TAIL, type Hint, refusedHint, useTreeDrag } from "./drag";
import { useSidebarNav } from "./focus";
import { canDelete, deletePlane } from "./remove";
import { RowAction, SidebarRow } from "./SidebarRow";
import { branchEnds, namesOf, showsNoPlanes, siblingNames, type VisibleRow } from "./tree";
import { type PlaneTree, ROOT_ID } from "./types";

/** What a cell dropped on a row says. */
const MOVE_HERE: Hint = { label: "Move here", icon: "move" };

export function PlanesTree({
	tree,
	rows,
	selKey,
	onToggle,
	reveal,
	onMore,
}: {
	tree: PlaneTree;
	rows: VisibleRow[];
	/** The solo plane: the selected row. "" on a desk. */
	selKey: string;
	onToggle: (key: string) => void;
	reveal: (key: string) => void;
	/** Ask a page more of a branch's child planes (SidebarRef `plane.page`). */
	onMore?: (parent: string) => void;
}) {
	const { dragKey, aim, rowProps, zoneProps } = useTreeDrag({
		tree,
		rows,
		reveal,
	});
	// A cell dragged onto a row: the same ring as a tree drop.
	const cellAim = useSidebarAim();
	const cellRing: { key: string; ok: boolean; hint: Hint } | null = cellAim
		? {
				key: cellAim.plane,
				ok: cellAim.refused === null,
				hint: cellAim.refused ? refusedHint(cellAim.refused) : MOVE_HERE,
			}
		: null;
	const ringed = aim && "ring" in aim.mark ? aim.mark.ring : null;
	const gap = aim && "gap" in aim.mark ? aim.mark : null;

	const items: React.ReactNode[] = [];
	// Where each branch's rows end: its "more" line goes there.
	const ends = onMore ? branchEnds(tree, rows) : null;
	rows.forEach((row, index) => {
		const ring = ringed === row.key && aim ? aim : cellRing?.key === row.id ? cellRing : null;
		// The line on the gap above this row, or under the last.
		const line =
			gap?.gap === index
				? "before"
				: gap?.gap === rows.length && index === rows.length - 1
					? "after"
					: null;
		const near = gap !== null && (gap.gap === index || gap.gap === index + 1);
		items.push(
			<div
				key={row.key}
				role="none"
				className={cn(sidebarRowWrap, near && sidebarDropQuiet)}
				{...{ [DROP_ROW]: row.key, [PLANE_ROW]: row.id }}
			>
				<PlaneRow
					row={row}
					next={rows[index + 1]}
					selected={row.key === selKey}
					drag={rowProps(row.key)}
					dragging={dragKey !== null}
					className={
						ring
							? ring.ok
								? sidebarDropInto
								: sidebarDropRefused
							: dragKey === row.key
								? sidebarDragging
								: undefined
					}
					onToggle={onToggle}
					reveal={reveal}
					tree={tree}
				/>
				{ring ? <DropHint hint={ring.hint} at /> : null}
				{line && gap && aim ? <DropLine edge={line} depth={gap.depth} hint={aim.hint} /> : null}
			</div>,
		);
		if (showsNoPlanes(row)) {
			items.push(
				<EmptyState
					key={`${row.key}:none`}
					role="none"
					size="sm"
					className={sidebarNoPlanes}
					style={sidebarIndent(row.depth + 1)}
				>
					No planes inside
				</EmptyState>,
			);
		}
		// Every branch that ends here: a "more" row under it while its parent holds more.
		for (const { parent, depth } of ends?.get(row.key) ?? []) {
			if (!onMore) break;
			items.push(
				<BranchMore key={`${parent}:more`} parent={parent} depth={depth} onMore={onMore} />,
			);
		}
	});

	return (
		// The drop zone: its gaps between rows are its own (`sidebarDropZone`).
		<div role="none" className={sidebarDropZone} {...zoneProps}>
			{items}
			{/* Under the last row: a drop here goes to the top level, last. */}
			<div className={sidebarDropTail} {...{ [DROP_TAIL]: "" }} />
		</div>
	);
}

/** A branch's "Show more" line, while its parent holds child planes past what it shows. */
function BranchMore({
	parent,
	depth,
	onMore,
}: {
	parent: string;
	depth: number;
	onMore: (parent: string) => void;
}) {
	const more = useBranchMore(parent);
	if (!more) return null;
	return (
		<div role="none" style={sidebarIndent(depth)}>
			<Button variant="ghost" size="sm" onClick={() => onMore(parent)}>
				Show more
			</Button>
		</div>
	);
}

function PlaneRow({
	row,
	next,
	selected,
	drag,
	dragging,
	className,
	onToggle,
	reveal,
	tree,
}: {
	row: VisibleRow;
	/** The row under it, where ArrowRight steps into an open row. */
	next: VisibleRow | undefined;
	selected: boolean;
	drag: React.HTMLAttributes<HTMLDivElement> & { draggable?: boolean };
	/** Some row is being dragged, so no row takes its hover look. */
	dragging: boolean;
	className?: string;
	onToggle: (key: string) => void;
	reveal: (key: string) => void;
	tree: PlaneTree;
}) {
	const { focusKey, tabKey } = useSidebarNav();
	const { key, id, depth, title, hasKids, open, pos, size } = row;

	const parent = tree[id]?.parent ?? ROOT_ID;
	const remove = useCallback(() => deletePlane(id, parent, title), [id, parent, title]);
	const add = () => openAddPlane({ parent: id });
	const edit: PlaneEdit = {
		name: title,
		icon: row.icon,
		rename: (next) => renameNode(id, parent, next),
		setIcon: (icon) => setNodeIcon(id, icon),
		taken: siblingNames(tree, id),
	};
	// The keyboard back on the row once the dialog closes.
	const backToRow = () => focusKey(key);
	const menu: PlaneMenuProps = {
		planeId: id,
		place: "sidebar",
		title,
		icon: row.icon,
		names: namesOf(tree, id),
		info: { parent },
		add,
		edit,
		remove: canDelete(tree, id) ? remove : null,
		desktop: DESKTOP_MOVES,
		onDialogDone: backToRow,
	};

	return (
		<SidebarRow
			rowKey={key}
			planeId={id}
			href={hrefFor(id)}
			label={title}
			selected={selected}
			depth={depth}
			level={depth + 1}
			posinset={pos}
			setsize={size}
			expanded={open}
			drag={drag}
			className={className}
			// Opening a plane reveals what is inside it, never folds it.
			onClick={() => {
				if (hasKids) reveal(key);
			}}
			onDoubleClick={() =>
				openPlaneDialog({ planeId: id, ...edit, focus: "name", onDone: backToRow })
			}
			onKeyDown={(e) => {
				if (e.target !== e.currentTarget) return;
				if (e.key === "ArrowRight") {
					// Unfold a folded row; step into an open one's first child.
					e.preventDefault();
					if (!open) onToggle(key);
					else if (hasKids && next) focusKey(next.key);
				} else if (e.key === "ArrowLeft") {
					// Fold an open row; otherwise climb to the parent.
					e.preventDefault();
					if (open) onToggle(key);
					else if (row.parent !== null) focusKey(row.parent);
				}
			}}
			menu={<PlaneMenuItems parts={contextParts} {...menu} />}
			icon={
				<>
					<NodeIcon icon={row.icon} id={row.id} className={sidebarIcon(!dragging)} />
					<IconButton
						variant="ghost"
						size="xs"
						ring="inset"
						tabIndex={tabKey === key ? 0 : -1}
						aria-label={open ? "Collapse" : "Expand"}
						aria-expanded={open}
						// No focus on a click (so nothing lingers once the pointer
						// leaves) and no drag of the row from here.
						onMouseDown={(e) => e.preventDefault()}
						onClick={(e) => {
							e.stopPropagation();
							onToggle(key);
						}}
						// Enter and Space press the button, kept from the row,
						// whose Enter opens the plane.
						onKeyDown={(e) => {
							if (e.key === "Enter" || e.key === " ") e.stopPropagation();
						}}
						className={sidebarTwisty(!dragging)}
					>
						<ChevronRight className={sidebarChevron(open)} />
					</IconButton>
				</>
			}
			trailing={{
				action: (
					<>
						<RowAction
							label={`Add plane in ${title}`}
							tip={
								<>
									Add plane inside
									<Shortcut keys={NEW_INSIDE_KEYS} size="sm" className={sidebarTooltipHint} />
								</>
							}
							onClick={add}
						>
							<Plus />
						</RowAction>
						<MoreMenu title={title} tabbable={tabKey === key} dragging={dragging}>
							<PlaneMenuItems parts={dropdownParts} {...menu} />
						</MoreMenu>
					</>
				),
			}}
		/>
	);
}

/**
 * The `...` and its dropdown. Its "More" tooltip never shows over the open
 * menu, nor on the focus the menu hands back to it when it closes: that one
 * waits until the pointer comes back or focus moves on (the kit Tooltip's
 * `canOpen`).
 */
function MoreMenu({
	title,
	tabbable,
	dragging,
	children,
}: {
	title: string;
	/** Its row is the body's tab stop, so Tab reaches it from there. */
	tabbable: boolean;
	/** Some row is being dragged, so no tooltip shows. */
	dragging: boolean;
	children: React.ReactNode;
}) {
	const [menu, setMenu] = useState(false);
	const handedBack = useRef(false);

	const onMenu = useCallback((next: boolean) => {
		setMenu(next);
		if (!next) handedBack.current = true;
	}, []);

	const canTip = useCallback(() => !menu && !dragging && !handedBack.current, [menu, dragging]);

	return (
		<DropdownMenu open={menu} onOpenChange={onMenu}>
			<Tooltip canOpen={canTip}>
				{/* The menu's trigger outside the tooltip's, so the row's hover
				    action still sees the menu's data-state and stays up while it
				    is open. */}
				<DropdownMenuTrigger asChild>
					<TooltipTrigger asChild>
						<IconButton
							variant="ghost"
							size="xs"
							ring="inset"
							tabIndex={tabbable ? 0 : -1}
							aria-label={`Actions for ${title}`}
							onPointerEnter={() => {
								handedBack.current = false;
							}}
							onBlur={() => {
								handedBack.current = false;
							}}
							className={sidebarRowAction}
						>
							<Ellipsis />
						</IconButton>
					</TooltipTrigger>
				</DropdownMenuTrigger>
				<TooltipContent side="bottom">More</TooltipContent>
			</Tooltip>
			<DropdownMenuContent align="start" className={planeMenu}>
				{children}
			</DropdownMenuContent>
		</DropdownMenu>
	);
}
