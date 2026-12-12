// A cell's controls, one per gutter, each in its gutter's 20px slot
// (a + b + a, tokens.css "Plane grid").
//
// Left, the grip (`LeftGutter`): it drags and, clicked, opens the cell's
// menu. The menu opens on the cell's facts (./InfoBlock.tsx), asked for as
// it opens, then its id, a row that copies, then what to do: insert a line
// above or below, the source, restart, move the cell to another plane
// (../transfer.ts), delete. A broken cell says so in its body. A read-only
// plane has no place to change, so its gutter keeps only the menu.
//
// Right, the add (`RightGutter`): a + that opens a line below the cell, the
// grip's twin, on the same first line. A read-only plane has none.
//
// Each is one control tall, never taller than the shortest cell
// (`docCellRow` holds every row to it), so it never reaches into its
// neighbour's row, and each row shows its own on its own: hovered, a
// control reached by keyboard, it is the one selected cell, or its menu is
// open (`docGutterLane`).
//
// Every glyph carries a tooltip and a label. A bare glyph in a margin is not
// self-explanatory, and `title` is not an affordance, it is a delay.

import {
	DropdownMenu,
	DropdownMenuContent,
	DropdownMenuItem,
	DropdownMenuSeparator,
	DropdownMenuShortcut,
	DropdownMenuTrigger,
	IconButton,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@nustackdev/ui-kit";
import {
	ArrowDown,
	ArrowRightLeft,
	ArrowUp,
	Check,
	Code,
	Ellipsis,
	GripVertical,
	Hash,
	Plus,
	RotateCw,
	Trash2,
} from "lucide-react";
import type * as React from "react";
import { useRef, useState } from "react";
import { useCopyRow } from "../core/clipboard";
import { docDragHandle, docGutterControls, docGutterLane } from "../design";
import type { CellState } from "../plane/types";
import type { InfoAsk } from "../space/info";
import { CellInfoBlock } from "./InfoBlock";

/** The left gutter: the grip, with the cell's menu. */
export function LeftGutter({
	editable,
	info,
	state,
	error,
	editing,
	onSetEditing,
	onDrag,
	onPlus,
	onPlusAbove,
	onDelete,
	onRestart,
	onTransfer,
	onSelect,
}: {
	/** The plane's setting. Off, only the menu remains, and it cannot delete or move. */
	editable: boolean;
	/** The cell, its plane and the slot whose run: what its menu asks `info` about. */
	info: InfoAsk;
	/** Its live status, which heads the menu. */
	state: CellState;
	error: string | null;
	editing: boolean;
	onSetEditing: (on: boolean) => void;
	/** A press on the grip. `onClick` runs when it never becomes a drag. None: a press is a click. */
	onDrag?: (e: React.PointerEvent, onClick: () => void) => void;
	/** Open a line below this cell. None where the plane takes no add. */
	onPlus?: () => void;
	/** Open a line above it. None where the plane cannot put one there. */
	onPlusAbove?: () => void;
	onDelete: () => void;
	/** Run the cell again. */
	onRestart: () => void;
	/** Open the plane picker for this cell. None where the plane offers no transfer. */
	onTransfer?: () => void;
	/** Select the cell and hand the plane the keyboard. */
	onSelect?: () => void;
}) {
	const cellId = info.id;
	// Controlled, so a press that turns into a drag never opens it
	// (../useCellDrag.ts).
	const [menu, setMenu] = useState(false);
	// Set by a pick that sends the caret somewhere of its own: the source, or
	// away with the cell. Anything else, a dismiss included, leaves the cell
	// selected, so its keys (Delete, arrows, Enter) work straight after.
	const sent = useRef(false);
	// Opening it selects this cell alone, so the menu reads as about this
	// cell and nothing else stays selected under it.
	const openMenu = (open: boolean) => {
		if (open) {
			sent.current = false;
			onSelect?.();
		}
		setMenu(open);
	};

	// The bare cell id: what every op on the wire is keyed by.
	const copy = useCopyRow(cellId);

	const label = editable && onDrag ? "Drag to reorder, click for options" : "Cell options";
	return (
		<div className={docGutterLane("left")} data-cell-gutter="">
			<div className={docGutterControls}>
				<DropdownMenu open={menu} onOpenChange={openMenu}>
					<Tooltip>
						<TooltipTrigger asChild>
							<DropdownMenuTrigger asChild>
								<IconButton
									variant="ghost"
									size="sm"
									aria-label={label}
									data-cell-grip=""
									// Its own mark: the tooltip's `data-state` wins the merge on this button.
									data-menu={menu ? "open" : undefined}
									// Prevented here, so the menu's own press never opens it.
									onPointerDown={
										editable && onDrag ? (e) => onDrag(e, () => openMenu(true)) : undefined
									}
									className={editable && onDrag ? docDragHandle : undefined}
								>
									{editable && onDrag ? <GripVertical /> : <Ellipsis />}
								</IconButton>
							</DropdownMenuTrigger>
						</TooltipTrigger>
						<TooltipContent side="top">{label}</TooltipContent>
					</Tooltip>
					<DropdownMenuContent
						align="start"
						className="w-72"
						// The caret goes where the action sends it, not back to the grip.
						onCloseAutoFocus={(e) => {
							e.preventDefault();
							if (!sent.current) onSelect?.();
						}}
					>
						<CellInfoBlock info={info} state={state} error={error} />
						<DropdownMenuSeparator />
						<DropdownMenuItem onSelect={copy.onSelect} aria-label="Copy cell ID">
							{copy.copied ? <Check /> : <Hash />}
							<span className="min-w-0 truncate font-mono text-xs">{cellId}</span>
							<DropdownMenuShortcut>{copy.copied ? "Copied" : "Copy"}</DropdownMenuShortcut>
						</DropdownMenuItem>
						<DropdownMenuSeparator />
						{editable ? (
							<>
								{onPlusAbove ? (
									<DropdownMenuItem
										onSelect={() => {
											sent.current = true;
											onPlusAbove();
										}}
									>
										<ArrowUp />
										Insert above
									</DropdownMenuItem>
								) : null}
								{onPlus ? (
									<DropdownMenuItem
										onSelect={() => {
											sent.current = true;
											onPlus();
										}}
									>
										<ArrowDown />
										Insert below
									</DropdownMenuItem>
								) : null}
								<DropdownMenuSeparator />
							</>
						) : null}
						<DropdownMenuItem
							onSelect={() => {
								sent.current = true;
								onSetEditing(!editing);
							}}
						>
							<Code />
							{editing ? "Hide source" : "Show source"}
						</DropdownMenuItem>
						<DropdownMenuItem onSelect={onRestart}>
							<RotateCw />
							Restart cell
						</DropdownMenuItem>
						{editable ? (
							<>
								<DropdownMenuSeparator />
								{onTransfer ? (
									<DropdownMenuItem
										onSelect={() => {
											sent.current = true;
											onTransfer();
										}}
									>
										<ArrowRightLeft />
										Move to plane…
									</DropdownMenuItem>
								) : null}
								<DropdownMenuItem
									variant="danger"
									onSelect={() => {
										sent.current = true;
										onDelete();
									}}
								>
									<Trash2 />
									Delete
								</DropdownMenuItem>
							</>
						) : null}
					</DropdownMenuContent>
				</DropdownMenu>
			</div>
		</div>
	);
}

/** The right gutter: the +, which opens a line below the cell. */
export function RightGutter({ onPlus }: { onPlus: () => void }) {
	return (
		<div className={docGutterLane("right")} data-cell-gutter="">
			<div className={docGutterControls}>
				<IconButton
					variant="ghost"
					size="sm"
					aria-label="Add a line below"
					tip="Add a line below"
					tipSide="top"
					data-cell-add=""
					onClick={onPlus}
				>
					<Plus />
				</IconButton>
			</div>
		</div>
	);
}
