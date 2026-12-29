// A Block's controls, one per gutter.
//
// Left, its menu: the id, which copies, then what to do. Right, the `+`, which
// opens a line below, level with the menu's glyph.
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
import { ArrowDown, ArrowUp, Check, Ellipsis, Hash, Plus, RotateCw, Trash2 } from "lucide-react";
import { useRef, useState } from "react";
import { useCopyRow } from "../core/clipboard";
import { docGutterControls, docGutterLane } from "../design";

const OPTIONS = "Block options";
const ADD = "Add a line below";

/** The left gutter: the menu of Block `id`. */
export function LeftGutter({
	id,
	onPlus,
	onPlusAbove,
	onRestart,
	onDelete,
	onSelect,
}: {
	id: string;
	/** Open a line below the Block. None where nothing can be added. */
	onPlus?: () => void;
	/** Open a line above it, as `onPlus`. */
	onPlusAbove?: () => void;
	onRestart: () => void;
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

	return (
		<div className={docGutterLane("left")} data-block-gutter="">
			<div className={docGutterControls}>
				<DropdownMenu
					open={open}
					// Opening it selects this Block alone, so the menu reads as about
					// this one and nothing else stays selected under it.
					onOpenChange={(next) => {
						if (next) {
							then.current = onSelect;
							onSelect();
						}
						setOpen(next);
					}}
				>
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
								>
									<Ellipsis />
								</IconButton>
							</DropdownMenuTrigger>
						</TooltipTrigger>
						<TooltipContent side="top">{OPTIONS}</TooltipContent>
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
						{onPlus && onPlusAbove ? (
							<>
								<DropdownMenuItem onSelect={sends(onPlusAbove)}>
									<ArrowUp />
									Insert above
								</DropdownMenuItem>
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
						{onDelete ? (
							<>
								<DropdownMenuSeparator />
								<DropdownMenuItem variant="danger" onSelect={sends(onDelete)}>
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
