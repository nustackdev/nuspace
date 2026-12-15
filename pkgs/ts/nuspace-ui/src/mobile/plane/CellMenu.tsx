// A cell's options, what a tap on it opens while its plane's cells are
// edited (./editing.ts): a kit DropdownMenu, drawn as a bottom sheet on the
// phone, and the source screen.
//
// The menu: the cell's facts and its last run, desktop's cell menu head
// (../../cellframe/InfoBlock.tsx), read-only, then Restart, Copy id, View
// source, Delete (no delete where the plane cannot be written). Key editing
// stays on desktop. Delete asks first (../remove.ts), then toasts desktop's
// Undo. Copy id says so in a toast. The writes are desktop's, through the
// PlaneRef's phone face (../../plane/phone/PhonePlane.tsx); the facts are
// SpaceRef `info`, asked as the menu opens, and the cell's rows, held while
// it is open, as desktop's are.
//
// View source opens the source read-only on a kit Screen, a level pushed on
// top: bound to a history mark, so back, a swipe or its AppBar's back leave
// it. Only the plane on screen mounts it: every screen with the mark opens.
// Its source is fed while it shows a cell.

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
import { CellInfoBlock } from "../../cellframe/InfoBlock";
import { mobileSourceBody } from "../../design";
import { cellKey, runKey, useEntry, useRun, useSource } from "../../space/store";
import { confirmCellDelete } from "../remove";

/** The mark the source screen's entry carries. */
export const SOURCE_MARK = "source";

export function CellMenu({
	plane,
	slot,
	run,
	id,
	removable,
	onClose,
	onRestart,
	onSource,
	onDelete,
}: {
	/** The plane the cell is in, and the slot whose run its facts are about. */
	plane: string;
	slot: string;
	/** The run the slot draws: the cell's status is its exec there. */
	run: string;
	/** The cell pressed, its rows held while the menu is open; null while none is, or once it is gone. */
	id: string | null;
	/** The plane takes a remove: Delete is offered. */
	removable: boolean;
	onClose: () => void;
	onRestart: (id: string) => void;
	onSource: (id: string) => void;
	onDelete: (id: string) => void;
}) {
	// A drawn cell is one run: its entry is the one the run row names.
	const exec = useRun(id && run ? runKey(run, id) : null);
	const entry = useEntry(exec?.entry || null);
	const copy = () =>
		void copyText(id ?? "").then((ok) =>
			toast(ok ? { title: "Cell id copied" } : { title: "Could not copy", description: id ?? "" }),
		);
	const remove = () =>
		void confirmCellDelete().then((yes) => {
			if (yes && id) onDelete(id);
		});

	return (
		<DropdownMenu open={!!id} onOpenChange={(open) => (open ? null : onClose())}>
			<DropdownMenuContent title={entry?.name || "Cell"} data-cell-menu={id ?? ""}>
				{id ? (
					<>
						<CellInfoBlock info={{ id, parent: plane, slot }} run={runKey(run, id)} />
						<DropdownMenuSeparator />
					</>
				) : null}
				<DropdownMenuItem data-action="restart" onSelect={() => id && onRestart(id)}>
					<RotateCw />
					Restart
				</DropdownMenuItem>
				<DropdownMenuItem data-action="copy" onSelect={copy}>
					<Copy />
					Copy id
				</DropdownMenuItem>
				<DropdownMenuItem data-action="source" onSelect={() => id && onSource(id)}>
					<CodeIcon />
					View source
				</DropdownMenuItem>
				{removable ? (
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
export function SourceScreen({ plane, id }: { plane: string; id: string | null }) {
	const entry = useEntry(id ? cellKey(plane, id) : null);
	const source = useSource(id)?.source;
	return (
		<Screen mark={SOURCE_MARK}>
			<ScreenContent side="right" aria-label="Source" data-source-screen="">
				<AppBar
					start={<AppBarBack />}
					title={entry?.name || id || "Cell"}
					subtitle="Source, read-only"
				/>
				<div className={mobileSourceBody}>
					<Code block value={source ?? ""} language="python" lineNumbers copyable maxHeight={0} />
				</div>
			</ScreenContent>
		</Screen>
	);
}
