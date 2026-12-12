// A cell's options, what a tap on it opens while its plane's cells are
// edited (./editing.ts): a kit DropdownMenu, drawn as a bottom sheet on the
// phone, and the source screen.
//
// The menu: the cell's facts and its last run, desktop's cell menu head
// (../../plane/cell/InfoBlock.tsx), read-only, then Restart, Copy id, View
// source, Delete (no delete where the plane cannot be written). Key editing
// stays on desktop. Delete asks first (../remove.ts), then toasts desktop's
// Undo. Copy id says so in a toast. The ops are desktop's, on the pane's own
// node (../../plane/ops.ts); the facts are asked for by the tap that opens
// it (./MobilePlane.tsx), as desktop's menu asks as it opens.
//
// View source opens the source read-only on a kit Screen, a level pushed on
// top: bound to a history mark, so back, a swipe or its AppBar's back leave
// it. Only the plane on screen mounts it: every screen with the mark opens.

import type { Path } from "@nustackdev/ui-core";
import {
	Code,
	copyText,
	DropdownMenu,
	DropdownMenuContent,
	DropdownMenuItem,
	DropdownMenuSeparator,
	History,
	toast,
} from "@nustackdev/ui-kit";
import { AppBar, AppBarBack, Screen, ScreenContent } from "@nustackdev/ui-kit/touch";
import { Code as CodeIcon, Copy, RotateCw, Trash2 } from "lucide-react";
import { mobileSourceBody } from "../../design";
import { CellInfoBlock } from "../../plane/cell/InfoBlock";
import type { Cell } from "../../plane/types";
import { confirmCellDelete } from "../remove";

/** The mark the source screen's entry carries. */
export const SOURCE_MARK = "source";

export function CellMenu({
	panePath,
	cell,
	editable,
	onClose,
	onRestart,
	onSource,
	onDelete,
}: {
	/** The pane node the cell's facts land on. */
	panePath: Path;
	/** The cell pressed, as it is now; undefined while none is, or once it is gone. */
	cell: Cell | undefined;
	/** The plane can be written: Delete is offered. */
	editable: boolean;
	onClose: () => void;
	onRestart: (id: string) => void;
	onSource: (id: string) => void;
	onDelete: (id: string) => void;
}) {
	const id = cell?.id ?? "";
	const copy = () =>
		void copyText(id).then((ok) =>
			toast(ok ? { title: "Cell id copied" } : { title: "Could not copy", description: id }),
		);
	const remove = () =>
		void confirmCellDelete().then((yes) => {
			if (yes) onDelete(id);
		});

	return (
		<DropdownMenu open={!!cell} onOpenChange={(open) => (open ? null : onClose())}>
			<DropdownMenuContent title={cell?.name || "Cell"} data-cell-menu={id}>
				{cell ? (
					<>
						<CellInfoBlock
							panePath={panePath}
							cellId={cell.id}
							state={cell.status.state}
							error={cell.status.error ?? null}
						/>
						<DropdownMenuSeparator />
					</>
				) : null}
				<DropdownMenuItem data-action="restart" onSelect={() => onRestart(id)}>
					<RotateCw />
					Restart
				</DropdownMenuItem>
				<DropdownMenuItem data-action="copy" onSelect={copy}>
					<Copy />
					Copy id
				</DropdownMenuItem>
				<DropdownMenuItem data-action="source" onSelect={() => onSource(id)}>
					<CodeIcon />
					View source
				</DropdownMenuItem>
				{editable ? (
					<DropdownMenuItem data-action="delete" variant="danger" onSelect={remove}>
						<Trash2 />
						Delete
					</DropdownMenuItem>
				) : null}
			</DropdownMenuContent>
		</DropdownMenu>
	);
}

/** Open the source screen: its entry pushed with the mark. */
export function openSource(): void {
	History.pushMark(SOURCE_MARK);
}

/** A cell's source, full screen and read-only, while the entry carries the mark. */
export function SourceScreen({ cell }: { cell: Cell | undefined }) {
	return (
		<Screen mark={SOURCE_MARK}>
			<ScreenContent side="right" aria-label="Source" data-source-screen="">
				<AppBar
					start={<AppBarBack />}
					title={cell?.name || cell?.id || "Cell"}
					subtitle="Source, read-only"
				/>
				<div className={mobileSourceBody}>
					<Code
						block
						value={cell?.source ?? ""}
						language="python"
						lineNumbers
						copyable
						maxHeight={0}
					/>
				</div>
			</ScreenContent>
		</Screen>
	);
}
