// The tree of the space: each Cell a `SidebarRow` at its depth, in the order
// the server sends. Two affordances, two jobs, no overlap:
//
//   * **the row navigates.** It is a link: plain opens the Cell, Cmd opens it
//     in a browser tab. As what it opens is the server's to say.
//   * **the chevron only folds.** It shows in the icon's place while the row
//     is hovered (the swap is CSS, design/sidebar.ts). A Cell with nothing in
//     it has none.
//
// A row has hover actions: that of a Page a `+` for a Page inside, and each its
// `...`, the menu of the Cell (../menu/CellMenu.tsx), also on a right-click.
//
// A branch shows its first children, and a row after them has more show.
//
// A row drags its Cell (./drag.ts), and the box around the rows takes the drop.
// A Block that is dragged off its Page lands on the row of another
// (../page/layout/drag.ts). Either way the row rings and says what the drop does.
//
// The rows are flat siblings, never nested in each other's DOM, so a row's
// `group/row` hover is its own.

import type { Props } from "@nustackdev/ui-core";
import {
	cn,
	DropdownMenu,
	DropdownMenuTrigger,
	IconButton,
	Shortcut,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@nustackdev/ui-kit";
import { ChevronDown, ChevronRight, Ellipsis, Plus } from "lucide-react";
import type * as React from "react";
import { useCallback, useRef, useState } from "react";
import { NEW_INSIDE_KEYS, openAddPage } from "../core/addPage";
import { emitCells } from "../core/wire";
import {
	sidebarChevron,
	sidebarDragging,
	sidebarDropInto,
	sidebarDropQuiet,
	sidebarDropRefused,
	sidebarDropTail,
	sidebarDropZone,
	sidebarIcon,
	sidebarRowAction,
	sidebarRowWrap,
	sidebarTooltipHint,
	sidebarTwisty,
} from "../design";
import { CellIcon } from "../icon/CellIcon";
import { CellDropdownContent } from "../menu/CellMenu";
import { useSidebarAim } from "../page/layout/drag";
import { ActionRow } from "./ActionRow";
import { DropHint, DropLine } from "./DropMarks";
import { blockHint, DROP_ROW, DROP_TAIL, type Hint, useTreeDrag } from "./drag";
import { useSidebarNav } from "./focus";
import { RowAction, SidebarRow } from "./SidebarRow";
import { type CellRow, rowKey, type TreeRow } from "./tree";

type Fold = (cell: string, open: boolean) => void;

export function CellsTree({
	cells,
	rows,
	selected,
	fold,
}: {
	/** The props of the `cells` node, which `rows` are of. */
	cells: Props;
	rows: TreeRow[];
	/** The Cell on the stage. */
	selected: string;
	fold: Fold;
}) {
	const { dragged, aim, rowProps, zoneProps } = useTreeDrag({ cells, rows, unfold: fold });
	const mark = aim?.mark;
	const block = useSidebarAim();
	const ring: { cell: string; hint: Hint } | null = block
		? { cell: block.page, hint: blockHint(block.refused) }
		: aim && "ring" in aim.mark
			? { cell: aim.mark.ring, hint: aim.hint }
			: null;

	const items = rows.map((row, i) => {
		const key = rowKey(row);
		if ("more" in row)
			return (
				<ActionRow
					key={key}
					rowKey={key}
					label="Show more"
					icon={ChevronDown}
					depth={row.depth}
					onClick={() => emitCells("cell.more", { cell: row.more })}
				/>
			);
		const hint = ring?.cell === row.id ? ring.hint : null;
		const line = mark && "line" in mark && mark.line === row.id ? mark : null;
		return (
			<div
				key={key}
				role="none"
				className={cn(sidebarRowWrap, line && sidebarDropQuiet)}
				{...{ [DROP_ROW]: row.id }}
			>
				<OneCell
					row={row}
					next={rows[i + 1]}
					selected={row.id === selected}
					fold={fold}
					drag={row.fixed ? undefined : rowProps(row.id)}
					dragging={dragged !== null}
					className={cn(
						hint && (hint.icon === "refused" ? sidebarDropRefused : sidebarDropInto),
						dragged === row.id && sidebarDragging,
					)}
				/>
				{hint ? <DropHint hint={hint} at /> : null}
				{line && aim ? <DropLine edge={line.edge} depth={line.depth} hint={aim.hint} /> : null}
			</div>
		);
	});

	return (
		<div role="none" className={sidebarDropZone} {...zoneProps}>
			{items}
			{/* Under the last row: a drop here goes to the top level, last. */}
			<div className={sidebarDropTail} {...{ [DROP_TAIL]: "" }} />
		</div>
	);
}

function OneCell({
	row,
	next,
	selected,
	fold,
	drag,
	dragging,
	className,
}: {
	row: CellRow;
	/** The row under it, where ArrowRight steps into an open row. */
	next: TreeRow | undefined;
	selected: boolean;
	fold: Fold;
	drag: React.HTMLAttributes<HTMLDivElement> | undefined;
	/** Some row is being dragged, so no row takes its hover look. */
	dragging: boolean;
	className: string;
}) {
	const { focusKey, tabKey } = useSidebarNav();
	const { id, look, depth, open, parent, pos, size } = row;
	const { name, inside } = look;
	const page = look.kind === "page";
	const tabbable = tabKey === id;

	return (
		<SidebarRow
			rowKey={id}
			label={name}
			selected={selected}
			depth={depth}
			drag={drag}
			className={className}
			place={{ cell: id, page, pos, size, open: inside ? open : undefined }}
			onKeyDown={(e) => {
				if (e.target !== e.currentTarget) return;
				if (e.key === "ArrowRight") {
					// Unfold a folded row; step into an open one's first child.
					e.preventDefault();
					if (!inside) return;
					if (!open) fold(id, true);
					else if (next && "id" in next && next.parent === id) focusKey(next.id);
				} else if (e.key === "ArrowLeft") {
					// Fold an open row; otherwise climb to the parent.
					e.preventDefault();
					if (open) fold(id, false);
					else if (parent !== null) focusKey(parent);
				}
			}}
			icon={
				<>
					<CellIcon look={look} id={id} className={sidebarIcon(inside && !dragging)} />
					{inside ? (
						<IconButton
							variant="ghost"
							size="xs"
							ring="inset"
							tabIndex={tabbable ? 0 : -1}
							aria-label={open ? "Collapse" : "Expand"}
							aria-expanded={open}
							// No focus on a click, so nothing lingers once the pointer leaves.
							onMouseDown={(e) => e.preventDefault()}
							onClick={() => fold(id, !open)}
							// Enter and Space press the button, kept from the row,
							// whose Enter opens the Cell.
							onKeyDown={(e) => {
								if (e.key === "Enter" || e.key === " ") e.stopPropagation();
							}}
							className={sidebarTwisty(!dragging)}
						>
							<ChevronRight className={sidebarChevron(open)} />
						</IconButton>
					) : null}
				</>
			}
			trailing={{
				action: (
					<>
						{page ? (
							<RowAction
								label={`Add page in ${name}`}
								tip={
									<>
										Add page inside
										<Shortcut keys={NEW_INSIDE_KEYS} size="sm" className={sidebarTooltipHint} />
									</>
								}
								onClick={() => openAddPage(id)}
							>
								<Plus />
							</RowAction>
						) : null}
						<MoreMenu cell={id} page={page} name={name} tabbable={tabbable} dragging={dragging} />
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
	cell,
	page,
	name,
	tabbable,
	dragging,
}: {
	cell: string;
	page: boolean;
	name: string;
	/** Its row is the body's tab stop, so Tab reaches it from there. */
	tabbable: boolean;
	/** Some row is being dragged, so no tooltip shows. */
	dragging: boolean;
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
							aria-label={`Actions for ${name}`}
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
			<CellDropdownContent cell={cell} page={page} align="start" />
		</DropdownMenu>
	);
}
