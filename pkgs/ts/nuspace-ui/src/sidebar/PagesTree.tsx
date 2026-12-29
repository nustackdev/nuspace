// The Pages tree: each Page a `SidebarRow` at its depth, in the order the
// server sends. Two affordances, two jobs, no overlap:
//
//   * **the row navigates.** It is a link: plain opens the Page, Cmd opens it
//     in a browser tab.
//   * **the chevron only folds.** It shows in the icon's place while the row
//     is hovered (the swap is CSS, design/sidebar.ts). Every Page folds, leaf
//     or not; an open leaf shows "No pages inside".
//
// A row's hover actions are `+`, a Page inside, and its `...`, the menu of the
// Page (../menu/PageMenu.tsx), also on a right-click.
//
// The rows are flat siblings, never nested in each other's DOM, so a row's
// `group/row` hover is its own.

import {
	DropdownMenu,
	DropdownMenuTrigger,
	EmptyState,
	IconButton,
	Shortcut,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@nustackdev/ui-kit";
import { ChevronRight, Ellipsis, Plus } from "lucide-react";
import { Fragment, useCallback, useRef, useState } from "react";
import { pageHref } from "../core/wire";
import {
	sidebarChevron,
	sidebarIcon,
	sidebarIndent,
	sidebarNoPages,
	sidebarRowAction,
	sidebarTooltipHint,
	sidebarTwisty,
} from "../design";
import { NodeIcon } from "../icon/NodeIcon";
import { PageDropdownContent } from "../menu/PageMenu";
import { NEW_INSIDE_KEYS, openAddPage } from "./add";
import { useSidebarNav } from "./focus";
import { RowAction, SidebarRow } from "./SidebarRow";
import type { VisibleRow } from "./tree";

type Fold = (page: string, open: boolean) => void;

export function PagesTree({
	rows,
	selected,
	fold,
}: {
	rows: VisibleRow[];
	/** The Page on the stage. */
	selected: string;
	fold: Fold;
}) {
	return rows.map((row, i) => (
		<Fragment key={row.id}>
			<PageRow row={row} next={rows[i + 1]} selected={row.id === selected} fold={fold} />
			{row.hasKids === false ? (
				<EmptyState
					role="none"
					size="sm"
					className={sidebarNoPages}
					style={sidebarIndent(row.depth + 1)}
				>
					No pages inside
				</EmptyState>
			) : null}
		</Fragment>
	));
}

function PageRow({
	row,
	next,
	selected,
	fold,
}: {
	row: VisibleRow;
	/** The row under it, where ArrowRight steps into an open row. */
	next: VisibleRow | undefined;
	selected: boolean;
	fold: Fold;
}) {
	const { focusKey, tabKey } = useSidebarNav();
	const { id, name, depth, open, pos, size } = row;
	const tabbable = tabKey === id;

	return (
		<SidebarRow
			rowKey={id}
			label={name}
			selected={selected}
			place={{ page: id, href: pageHref(id), depth, pos, size, open }}
			onKeyDown={(e) => {
				if (e.target !== e.currentTarget) return;
				if (e.key === "ArrowRight") {
					// Unfold a folded row; step into an open one's first child.
					e.preventDefault();
					if (!open) fold(id, true);
					else if (row.hasKids && next) focusKey(next.id);
				} else if (e.key === "ArrowLeft") {
					// Fold an open row; otherwise climb to the parent.
					e.preventDefault();
					if (open) fold(id, false);
					else if (row.parent !== null) focusKey(row.parent);
				}
			}}
			icon={
				<>
					<NodeIcon icon={row.icon} id={id} className={sidebarIcon(true)} />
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
						// whose Enter opens the Page.
						onKeyDown={(e) => {
							if (e.key === "Enter" || e.key === " ") e.stopPropagation();
						}}
						className={sidebarTwisty}
					>
						<ChevronRight className={sidebarChevron(open)} />
					</IconButton>
				</>
			}
			trailing={{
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
