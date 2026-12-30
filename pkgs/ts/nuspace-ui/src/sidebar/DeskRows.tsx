// The rows of a desk folder, by kind:
//
//   a Cell alone   its icon and its name. Navigated away (it has a recent),
//                  `[icon] / name`: the icon is the original's, and a click on
//                  it resets the item. On hover: keep and reset, when
//                  navigated, and close
//   Strip          opens the strip. Its chevron folds it
//   Column         some panes on top of each other: opens the strip with its
//                  top pane in focus. Its chevron folds it
//   a pane         as a Cell alone, and opens the strip with that pane in focus
//
// Close takes an item, a pane or a column off the desk, on every row. An item
// drags by its row, and a pane by its own (./DeskFolders.tsx).

import type { Props } from "@nustackdev/ui-core";
import { IconButton } from "@nustackdev/ui-kit";
import { ChevronRight, Columns3, Pin, RotateCcw, Rows3, X } from "lucide-react";
import type * as React from "react";
import { changeDesk, knownDesks } from "../core/desks";
import { deskHref, landOn } from "../core/router";
import { cellProp, type Desk, type Links, type ListedCell, type Look, nameOf } from "../core/wire";
import {
	sidebarChevron,
	sidebarCrumbSlash,
	sidebarIcon,
	sidebarResetIcon,
	sidebarTwisty,
} from "../design";
import * as M from "../desk/model";
import { CellIcon } from "../icon/CellIcon";
import { useSidebarNav } from "./focus";
import {
	arrowMove,
	COLUMN_TITLE,
	type FolderRow,
	rowDepth,
	STRIP_TITLE,
	setFolded,
} from "./folders";
import { RowAction, SidebarRow } from "./SidebarRow";

/** How a Cell on a desk looks, off the props of the `cells` node. Null there is one that isn't in the space. */
function lookOf(props: Props, cell: string): { look: Look; missing: boolean } {
	const said = props[cellProp(cell)] as ListedCell | null | undefined;
	const look = said ?? { name: "", icon: "", kind: "", spec: "" };
	return {
		look: { ...look, name: said === null ? "Missing" : nameOf(cell, look.name) },
		missing: said === null,
	};
}

export function DeskRow({
	desk,
	row,
	next,
	cells,
	selected,
	drag,
	className,
}: {
	/** The id of its desk. */
	desk: string;
	row: FolderRow;
	/** The row under it, where ArrowRight steps into an open one. */
	next: FolderRow | undefined;
	/** The props of the `cells` node. */
	cells: Props;
	selected: boolean;
	drag: React.HTMLAttributes<HTMLDivElement> | undefined;
	className?: string;
}) {
	const { focusKey } = useSidebarNav();
	const { item } = row;
	const change = (move: (d: Desk) => Desk) => changeDesk(desk, move);
	const shared = {
		rowKey: row.key,
		depth: rowDepth(row),
		selected,
		drag,
		className,
		onKeyDown: (e: React.KeyboardEvent<HTMLElement>) => {
			if (e.target !== e.currentTarget) return;
			if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
			const move = arrowMove(desk, row, e.key, next);
			if (!move) return;
			e.preventDefault();
			if ("focus" in move) focusKey(move.focus);
			else setFolded(row.key, "open" in row && row.open);
		},
	};
	const href = deskHref(desk, item);

	if (row.kind === "strip" || row.kind === "column") {
		const strip = row.kind === "strip";
		const Glyph = strip ? Columns3 : Rows3;
		const label = strip ? STRIP_TITLE : COLUMN_TITLE;
		return (
			<SidebarRow
				{...shared}
				label={label}
				link={{ href, open: row.open, pane: strip ? undefined : row.cells[0] }}
				icon={
					<>
						<Glyph aria-hidden="true" className={sidebarIcon(true)} />
						<IconButton
							variant="ghost"
							size="xs"
							ring="inset"
							tabIndex={-1}
							aria-label={`${row.open ? "Collapse" : "Expand"} ${label.toLowerCase()}`}
							aria-expanded={row.open}
							onMouseDown={(e) => e.preventDefault()}
							onClick={() => setFolded(row.key, row.open)}
							className={sidebarTwisty(true)}
						>
							<ChevronRight className={sidebarChevron(row.open)} />
						</IconButton>
					</>
				}
				trailing={{
					action: (
						<RowAction
							label={`Close ${label.toLowerCase()}`}
							tip="Close"
							onClick={() =>
								change((d) => (strip ? M.closeItem(d, item) : M.closeColumn(d, item, row.column)))
							}
						>
							<X />
						</RowAction>
					),
				}}
			/>
		);
	}

	const pane = row.kind === "pane" ? row.cell : "";
	const reset = () => {
		const held = knownDesks()?.[desk];
		if (held) landOn(desk, item, M.reset(held, item, pane));
	};
	return (
		<CellOnDesk
			{...shared}
			href={href}
			pane={pane}
			links={row.links}
			cells={cells}
			onKeep={() => change((d) => M.keep(d, item, pane))}
			onReset={reset}
			onClose={() => change((d) => (pane ? M.closePane(d, item, pane) : M.closeItem(d, item)))}
		/>
	);
}

/** The row of a Cell alone or of a pane. */
function CellOnDesk({
	href,
	pane,
	links,
	cells,
	onKeep,
	onReset,
	onClose,
	...row
}: Omit<React.ComponentProps<typeof SidebarRow>, "icon" | "label" | "link" | "lead"> & {
	href: string;
	/** The Cell of the pane, "" for a Cell alone. */
	pane: string;
	links: Links;
	cells: Props;
	onKeep: () => void;
	onReset: () => void;
	onClose: () => void;
}) {
	const { cell } = M.shown(links);
	const { look, missing } = lookOf(cells, cell);
	const original = lookOf(cells, links.original.cell).look;
	const navigated = links.recent !== undefined;
	const back = `Reset to ${original.name}`;
	return (
		<SidebarRow
			{...row}
			label={look.name}
			link={{ href, cell, quiet: missing, pane: pane || undefined }}
			icon={
				navigated ? (
					<IconButton
						variant="ghost"
						size="xs"
						ring="inset"
						tabIndex={-1}
						aria-label={back}
						tip={back}
						onMouseDown={(e) => e.preventDefault()}
						onClick={onReset}
						className={sidebarResetIcon}
					>
						<CellIcon look={original} id={links.original.cell} />
					</IconButton>
				) : (
					<CellIcon look={look} id={cell} className={sidebarIcon(false)} />
				)
			}
			lead={
				navigated ? (
					<span aria-hidden="true" className={sidebarCrumbSlash}>
						/
					</span>
				) : undefined
			}
			trailing={{
				action: (
					<>
						{navigated ? (
							<>
								<RowAction label={`Keep ${look.name}`} tip="Keep" onClick={onKeep}>
									<Pin />
								</RowAction>
								<RowAction label={`${back} from ${look.name}`} tip={back} onClick={onReset}>
									<RotateCcw />
								</RowAction>
							</>
						) : null}
						<RowAction label={`Close ${look.name}`} tip="Close" onClick={onClose}>
							<X />
						</RowAction>
					</>
				),
			}}
		/>
	);
}
