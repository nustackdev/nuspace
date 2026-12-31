// The row: the one line everything in the sidebar is. An icon lane, a label,
// and one optional trailing thing, a shortcut or hover actions (`RowAction`).
//
// A row with a `place` is a Cell in the tree, and one with a `link` is what is
// on a desk: its label is a real anchor, so the shell's anchor catcher takes a
// plain click and a Cmd click stays the browser's, and Enter or Space on the
// row clicks it the same way. A right-click on a Cell in the tree opens its
// menu. A row without either is a button.
//
// The row, not the anchor, is the focusable item: one tab stop for the whole
// body (./focus.ts), the anchor out of the tab order.

import {
	cn,
	IconButton,
	NavLink,
	ROVING_KEY,
	Shortcut,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@softstone/ui";
import type * as React from "react";
import { RunDot } from "../cell/RunDot";
import { CELL_ATTR } from "../core/addPage";
import { PANE_ATTR } from "../core/open";
import { cellHref } from "../core/wire";
import {
	sidebarHoverAction,
	sidebarIndent,
	sidebarLabel,
	sidebarLane,
	sidebarLink,
	sidebarRow,
	sidebarRowAction,
	sidebarTitle,
	sidebarTooltipWide,
	sidebarTrailing,
} from "../design";
import { CellContextMenu } from "../menu/CellMenu";
import { useSidebarNav } from "./focus";

/** The one thing a row may carry at its end. */
export type Trailing =
	/** Keys by name, always shown; the softstone `Shortcut` spells them. */
	| { shortcut: readonly string[] }
	/** A control shown on hover, on keyboard focus and while its menu is open. */
	| { action: React.ReactNode };

/** The Cell of a row, and where it is in the tree. */
export type TreePlace = {
	cell: string;
	/** Whether it is a Page. Any other shows a step back. */
	page: boolean;
	/** 1-based, and the number of its siblings, -1 when that isn't known. */
	pos: number;
	size: number;
	/** Undefined for one with nothing in it. */
	open: boolean | undefined;
};

/** Where the row of a desk leads. */
export type DeskLink = {
	href: string;
	/** The Cell whose last Run its dot says, if it is of one. */
	cell?: string;
	/** Whether that shows a step back, as one that isn't in the space. */
	quiet?: boolean;
	/** Whether what is under it shows. Undefined for one with nothing under it. */
	open?: boolean;
	/** The Cell of the pane that gets the focus there. */
	pane?: string;
};

export type SidebarRowProps = {
	/** What the body's focus addresses this row by. Unique in the sidebar. */
	rowKey: string;
	/** The icon lane: a glyph, or for a tree row the icon and the chevron that swaps in. */
	icon: React.ReactNode;
	label: string;
	/** For the row of a Cell in the tree, which is a link. */
	place?: TreePlace;
	/** For the row of something on a desk, a link too. Without either the row is a button. */
	link?: DeskLink;
	/** Between the icon and the label. */
	lead?: React.ReactNode;
	/** How deep it is in the tree. Left out for a row outside it. */
	depth?: number;
	/** Whether what is under a button row shows. Undefined for one with nothing under it. */
	open?: boolean;
	/** A sentence about it, shown beside the sidebar while the row is hovered. */
	tip?: string;
	selected?: boolean;
	trailing?: Trailing;
	/** What makes it one that can be dragged (./drag.ts). */
	drag?: React.HTMLAttributes<HTMLDivElement>;
	className?: string;
	/** A button row's press: a click, Enter or Space. */
	onClick?: () => void;
	/** Keys on top of the body's arrows. `preventDefault` to keep Enter and Space from the row. */
	onKeyDown?: (e: React.KeyboardEvent<HTMLDivElement>) => void;
};

export function SidebarRow({
	rowKey,
	icon,
	label,
	place,
	link = place && { ...place, href: cellHref(place.cell), quiet: !place.page },
	lead,
	depth,
	open = link?.open,
	tip,
	selected = false,
	trailing,
	drag,
	className,
	onClick,
	onKeyDown,
}: SidebarRowProps) {
	const { tabKey, setActiveKey, arrows } = useSidebarNav();

	const keyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
		if (arrows(e, rowKey)) return;
		onKeyDown?.(e);
		if (e.defaultPrevented || e.target !== e.currentTarget) return;
		if (e.key !== "Enter" && e.key !== " ") return;
		e.preventDefault();
		// The link's own click, so the anchor catcher reads it.
		if (link) e.currentTarget.querySelector<HTMLElement>("[data-row-link]")?.click();
		else onClick?.();
	};

	const row = (
		<div
			className={cn(sidebarRow(selected, depth === undefined), className)}
			style={depth === undefined ? undefined : sidebarIndent(depth)}
			role="treeitem"
			tabIndex={tabKey === rowKey ? 0 : -1}
			{...{ [ROVING_KEY]: rowKey, [CELL_ATTR]: place?.cell }}
			aria-selected={selected}
			aria-expanded={open}
			aria-level={depth === undefined ? undefined : depth + 1}
			aria-posinset={place?.pos}
			aria-setsize={place?.size}
			onFocus={(e) => {
				if (e.target === e.currentTarget) setActiveKey(rowKey);
			}}
			onKeyDown={keyDown}
			onClick={onClick}
			{...drag}
		>
			<span data-drag-icon className={sidebarLane}>
				{icon}
			</span>
			{lead}
			{link ? (
				<NavLink
					size="sm"
					active={selected}
					href={link.href}
					data-row-link=""
					{...{ [PANE_ATTR]: link.pane }}
					tabIndex={-1}
					// The row is what is dragged, never its address.
					draggable={false}
					className={sidebarLink(!link.quiet)}
				>
					<span data-drag-title className={sidebarTitle}>
						{label}
					</span>
					{link.cell ? <RunDot cell={link.cell} /> : null}
				</NavLink>
			) : (
				<span className={sidebarLabel}>
					<span className={sidebarTitle}>{label}</span>
				</span>
			)}
			{trailing ? <TrailingThing trailing={trailing} /> : null}
		</div>
	);

	if (tip)
		return (
			<Tooltip>
				<TooltipTrigger asChild>{row}</TooltipTrigger>
				<TooltipContent side="right" className={sidebarTooltipWide}>
					{tip}
				</TooltipContent>
			</Tooltip>
		);
	if (!place) return row;
	return <CellContextMenu cell={place.cell}>{row}</CellContextMenu>;
}

function TrailingThing({ trailing }: { trailing: Trailing }) {
	if ("shortcut" in trailing)
		return (
			<Shortcut
				keys={trailing.shortcut}
				variant="ghost"
				size="sm"
				className={sidebarTrailing}
				aria-hidden="true"
			/>
		);
	return (
		<div data-row-action="" className={sidebarHoverAction}>
			{trailing.action}
		</div>
	);
}

/**
 * A row's hover action: a small ghost icon button with its tooltip, out of
 * the tab order (the row is the tab stop), its click kept from the row.
 */
export function RowAction({
	label,
	tip,
	onClick,
	children,
}: {
	label: string;
	tip: React.ReactNode;
	onClick: () => void;
	children: React.ReactNode;
}) {
	return (
		<IconButton
			variant="ghost"
			size="xs"
			ring="inset"
			tabIndex={-1}
			aria-label={label}
			tip={tip}
			onClick={(e) => {
				e.stopPropagation();
				onClick();
			}}
			className={sidebarRowAction}
		>
			{children}
		</IconButton>
	);
}
