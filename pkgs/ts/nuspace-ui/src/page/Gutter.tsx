// A Block's controls, one per gutter.
//
// Left, the grip: it drags the Block (./layout/drag.ts), and a click on it opens
// its menu, the id, which copies, then what to do. Where nothing can be moved it
// is only the button of that menu. Right, the `+`, which opens a
// line below, level with the grip.
//
// Each is one control tall, never taller than the shortest Block, so it never
// reaches into its neighbour's row, and each row shows its own: hovered, a
// control reached by keyboard, it is the one selected Block, or its menu is
// open (`docGutterLane`).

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
	Ellipsis,
	GripVertical,
	Hash,
	Plus,
	RotateCw,
	Trash2,
} from "lucide-react";
import { type PointerEvent, useRef, useState } from "react";
import { useCopyRow } from "../core/clipboard";
import { docDragHandle, docGutterControls, docGutterLane } from "../design";

const OPTIONS = "Block options";
const GRIP = "Drag to move, click for options";
const ADD = "Add a line below";

/** The left gutter: the grip of Block `id`, with its menu. */
export function LeftGutter({
	id,
	onDrag,
	onPlus,
	onPlusAbove,
	onRestart,
	onMove,
	onDelete,
	onSelect,
}: {
	id: string;
	/** A press on the grip. `onClick` runs when it never becomes a drag. None where nothing can be moved. */
	onDrag?: (e: PointerEvent, onClick: () => void) => void;
	/** Open a line below the Block. None where nothing can be added. */
	onPlus?: () => void;
	/** Open a line above it. None where there is no place for one, as under a strip. */
	onPlusAbove?: () => void;
	onRestart: () => void;
	/** Pick another Page for it. None where nothing can be removed. */
	onMove?: () => void;
	/** None where nothing can be removed. */
	onDelete?: () => void;
	/** Select the Block and hand the Page the keyboard. */
	onSelect: () => void;
}) {
	const [open, setOpen] = useState(false);
	// A pick that sends the caret somewhere of its own. It waits until the menu
	// is gone, which holds the focus while it is there. Anything else, a dismiss
	// included, leaves the Block selected, so its keys (Delete, arrows, Enter)
	// work straight after.
	const then = useRef(onSelect);
	const copy = useCopyRow(id);
	const sends = (act: () => void) => () => {
		then.current = act;
	};

	// Opening it selects this Block alone, so the menu reads as about this one
	// and nothing else stays selected under it.
	const openMenu = (next: boolean) => {
		if (next) {
			then.current = onSelect;
			onSelect();
		}
		setOpen(next);
	};

	return (
		<div className={docGutterLane("left")} data-block-gutter="">
			<div className={docGutterControls}>
				<DropdownMenu open={open} onOpenChange={openMenu}>
					<Tooltip>
						<TooltipTrigger asChild>
							<DropdownMenuTrigger asChild>
								<IconButton
									variant="ghost"
									size="sm"
									aria-label={OPTIONS}
									data-block-grip=""
									// Its own mark: the tooltip's `data-state` wins the merge on this button.
									data-menu={open ? "open" : undefined}
									// Prevented there, so the menu's own press never opens it.
									onPointerDown={onDrag && ((e) => onDrag(e, () => openMenu(true)))}
									className={onDrag && docDragHandle}
								>
									{onDrag ? <GripVertical /> : <Ellipsis />}
								</IconButton>
							</DropdownMenuTrigger>
						</TooltipTrigger>
						<TooltipContent side="top">{onDrag ? GRIP : OPTIONS}</TooltipContent>
					</Tooltip>
					<DropdownMenuContent
						align="start"
						className="w-72"
						onCloseAutoFocus={(e) => {
							e.preventDefault();
							then.current();
						}}
					>
						<DropdownMenuItem onSelect={copy.onSelect} aria-label="Copy ID">
							{copy.copied ? <Check /> : <Hash />}
							<span className="min-w-0 truncate font-mono text-xs">{id}</span>
							<DropdownMenuShortcut>{copy.copied ? "Copied" : "Copy ID"}</DropdownMenuShortcut>
						</DropdownMenuItem>
						<DropdownMenuSeparator />
						{onPlus ? (
							<>
								{onPlusAbove ? (
									<DropdownMenuItem onSelect={sends(onPlusAbove)}>
										<ArrowUp />
										Insert above
									</DropdownMenuItem>
								) : null}
								<DropdownMenuItem onSelect={sends(onPlus)}>
									<ArrowDown />
									Insert below
								</DropdownMenuItem>
								<DropdownMenuSeparator />
							</>
						) : null}
						<DropdownMenuItem onSelect={onRestart}>
							<RotateCw />
							Restart
						</DropdownMenuItem>
						{onMove || onDelete ? <DropdownMenuSeparator /> : null}
						{onMove ? (
							<DropdownMenuItem onSelect={sends(onMove)}>
								<ArrowRightLeft />
								Move to page…
							</DropdownMenuItem>
						) : null}
						{onDelete ? (
							<DropdownMenuItem variant="danger" onSelect={sends(onDelete)}>
								<Trash2 />
								Delete
							</DropdownMenuItem>
						) : null}
					</DropdownMenuContent>
				</DropdownMenu>
			</div>
		</div>
	);
}

/** The right gutter: the `+`. */
export function RightGutter({ onPlus }: { onPlus: () => void }) {
	return (
		<div className={docGutterLane("right")} data-block-gutter="">
			<div className={docGutterControls}>
				<IconButton
					variant="ghost"
					size="sm"
					aria-label={ADD}
					tip={ADD}
					tipSide="top"
					data-block-add=""
					onClick={onPlus}
				>
					<Plus />
				</IconButton>
			</div>
		</div>
	);
}
