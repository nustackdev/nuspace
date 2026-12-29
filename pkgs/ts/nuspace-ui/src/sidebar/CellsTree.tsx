// The tree of the space: each Cell a `SidebarRow` at its depth, in the order
// the server sends. Two affordances, two jobs, no overlap:
//
//   * **the row navigates.** It is a link: plain opens the Cell, Cmd opens it
//     in a browser tab. As what it opens is the server's to say.
//   * **the chevron only folds.** It shows in the icon's place while the row
//     is hovered (the swap is CSS, design/sidebar.ts). A Cell with nothing in
//     it has none.
//
// The row of a Page has hover actions, `+` for a Page inside and its `...`, the
// menu of the Page (../menu/PageMenu.tsx), also on a right-click.
//
// A branch shows its first children, and a row after them has more show.
//
// The rows are flat siblings, never nested in each other's DOM, so a row's
// `group/row` hover is its own.

import {
	DropdownMenu,
	DropdownMenuTrigger,
	IconButton,
	Shortcut,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@nustackdev/ui-kit";
import { ChevronDown, ChevronRight, Ellipsis, Plus } from "lucide-react";
import { useCallback, useRef, useState } from "react";
import { NEW_INSIDE_KEYS, openAddPage } from "../core/addPage";
import { emitCells } from "../core/wire";
import {
	sidebarChevron,
	sidebarIcon,
	sidebarRowAction,
	sidebarTooltipHint,
	sidebarTwisty,
} from "../design";
import { CellIcon } from "../icon/CellIcon";
import { PageDropdownContent } from "../menu/PageMenu";
import { ActionRow } from "./ActionRow";
import { useSidebarNav } from "./focus";
import { RowAction, SidebarRow } from "./SidebarRow";
import { type CellRow, rowKey, type TreeRow } from "./tree";

type Fold = (cell: string, open: boolean) => void;

export function CellsTree({
	rows,
	selected,
	fold,
}: {
	rows: TreeRow[];
	/** The Cell on the stage. */
	selected: string;
	fold: Fold;
}) {
	return rows.map((row, i) => {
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
		return (
			<OneCell key={key} row={row} next={rows[i + 1]} selected={row.id === selected} fold={fold} />
		);
	});
}

function OneCell({
	row,
	next,
	selected,
	fold,
}: {
	row: CellRow;
	/** The row under it, where ArrowRight steps into an open row. */
	next: TreeRow | undefined;
	selected: boolean;
	fold: Fold;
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
					<CellIcon look={look} id={id} className={sidebarIcon(inside)} />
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
							className={sidebarTwisty}
						>
							<ChevronRight className={sidebarChevron(open)} />
						</IconButton>
					) : null}
				</>
			}
			trailing={
				page
					? {
							action: (
								<>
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
									<MoreMenu page={id} name={name} tabbable={tabbable} />
								</>
							),
						}
					: undefined
			}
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
	page,
	name,
	tabbable,
}: {
	page: string;
	name: string;
	/** Its row is the body's tab stop, so Tab reaches it from there. */
	tabbable: boolean;
}) {
	const [menu, setMenu] = useState(false);
	const handedBack = useRef(false);

	const onMenu = useCallback((next: boolean) => {
		setMenu(next);
		if (!next) handedBack.current = true;
	}, []);

	const canTip = useCallback(() => !menu && !handedBack.current, [menu]);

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
			<PageDropdownContent page={page} align="start" />
		</DropdownMenu>
	);
}
