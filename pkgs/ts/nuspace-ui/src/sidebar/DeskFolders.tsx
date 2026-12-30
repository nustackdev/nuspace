// The desks: a folder for each (./DeskFolder.tsx), over the tree, in the order
// somebody gave them. This is the list, and what the folders share while a
// drag is on:
//
//   drops     one aim at a time over all of them, offered only where the table
//             writes something (../desk/dnd.ts). It says what the drop does, or
//             why it is refused
//   lifted    the row that is dragged, dimmed
//   order     a desk that is dragged by its title, and where it would land
//   renaming  whose title is a field

import type { Props } from "@nustackdev/ui-core";
import type * as React from "react";
import { useEffect, useMemo, useState } from "react";
import { moveDesk, useDeskOrder, useDesks } from "../core/desks";
import type { Desk } from "../core/wire";
import { canDrop, dropOn, whyNot } from "../desk/dnd";
import { dragging, dragKind, dragSource, type Payload, readDrag } from "../drag/payload";
import { type Aimed, DeskFolder, type Hit } from "./DeskFolder";
import { deskHint, useSettle } from "./drag";
import { emptyKey, type FolderRow, folderKey, folderRows, useFolds } from "./folders";

/** A desk, as its folder draws it. */
export type Folder = { id: string; desk: Desk; folded: boolean; rows: FolderRow[] };

/** The folders in their order, for the body's one tab stop and for drawing. */
export function useFolders(): Folder[] {
	const desks = useDesks();
	const order = useDeskOrder();
	const folds = useFolds();
	return useMemo(
		() =>
			order.flatMap((id) => {
				const desk = desks?.[id];
				if (!desk) return [];
				const folded = folds.has(folderKey(id));
				return [{ id, desk, folded, rows: folded ? [] : folderRows(id, desk, folds) }];
			}),
		[desks, order, folds],
	);
}

/** The keys of the rows they draw, in order, that of an empty desk too. */
export function folderKeys(folders: Folder[]): string[] {
	return folders.flatMap(({ id, folded, rows }) =>
		folded || rows.length ? rows.map((row) => row.key) : [emptyKey(id)],
	);
}

export function DeskFolders({
	folders,
	cells,
	selected,
}: {
	folders: Folder[];
	/** The props of the `cells` node: how the Cells on the desks look. */
	cells: Props;
	/** The key of the row of what the stage shows. */
	selected: string | null;
}) {
	const [aim, setAim] = useState<Aimed | null>(null);
	const [lifted, setLifted] = useState<string | null>(null);
	const [renaming, setRenaming] = useState<string | null>(null);
	const [moving, setMoving] = useState<string | null>(null);
	const [place, setPlace] = useState<{ desk: string; edge: "before" | "after" } | null>(null);
	const { settled, reset } = useSettle();

	const show = (next: Aimed | null) =>
		setAim((was) => (JSON.stringify(was) === JSON.stringify(next) ? was : next));

	// However a drag ends, and wherever.
	useEffect(() => {
		const end = () => {
			setAim(null);
			setLifted(null);
			setMoving(null);
			setPlace(null);
			reset();
		};
		document.addEventListener("dragend", end);
		document.addEventListener("drop", end);
		return () => {
			document.removeEventListener("dragend", end);
			document.removeEventListener("drop", end);
		};
	}, [reset]);

	/** The aim of a drag event that hits `hit`. Between two rows the one there is holds. */
	const judge = (hit: Hit): Aimed | null => {
		if ("keep" in hit) return aim?.desk === hit.keep ? aim : null;
		const payload = dragging();
		if (canDrop(payload, hit.target)) return { ...hit, hint: deskHint(payload, hit.target) };
		const why = whyNot(payload, hit.target);
		return why ? { ...hit, mark: { ring: true }, hint: { label: why, icon: "refused" } } : null;
	};

	/** What makes an element one to drop on, `at` saying what a drag event hits there. */
	const dropOnto = (at: (e: React.DragEvent<HTMLElement>) => Hit) => ({
		onDragOver: (e: React.DragEvent<HTMLElement>) => {
			if (!dragKind(e.dataTransfer.types)) return;
			const now = judge(at(e));
			show(now);
			if (!now || now.hint.icon === "refused") return;
			e.preventDefault();
			e.dataTransfer.dropEffect = "move";
		},
		onDrop: (e: React.DragEvent<HTMLElement>) => {
			const payload = readDrag(e.dataTransfer);
			const now = payload && judge(at(e));
			if (!now || now.hint.icon === "refused") return;
			e.preventDefault();
			dropOn(payload, now.target);
		},
	});

	const dragOf = (key: string, payload: Payload) => {
		const source = dragSource(() => payload);
		return {
			...source,
			onDragStart: (e: React.DragEvent) => {
				source.onDragStart(e);
				setLifted(key);
			},
		};
	};

	const placed = (dragged: string, edge: "before" | "after", nr: number) => {
		const rest = folders.slice(edge === "before" ? nr : nr + 1).filter((f) => f.id !== dragged);
		moveDesk(dragged, rest[0]?.id ?? "");
	};

	return (
		<div
			role="none"
			// No box: it is there for a drag that leaves them all.
			className="contents"
			onDragLeave={(e) => {
				if (e.currentTarget.contains(e.relatedTarget as Node | null)) return;
				setAim(null);
				setPlace(null);
				reset();
			}}
		>
			{folders.map((folder, nr) => (
				<DeskFolder
					key={folder.id}
					folder={folder}
					cells={cells}
					selected={selected}
					aim={aim?.desk === folder.id ? aim : null}
					lifted={lifted}
					renaming={renaming === folder.id}
					onRenaming={(on) => setRenaming(on ? folder.id : null)}
					order={{
						moving,
						edge: place?.desk === folder.id ? place.edge : null,
						onStart: () => setMoving(folder.id),
						onAim: (edge) => {
							if (place?.desk !== folder.id || place.edge !== edge)
								setPlace({ desk: folder.id, edge });
						},
						onDrop: (dragged, edge) => placed(dragged, edge, nr),
					}}
					dropOnto={dropOnto}
					dragOf={dragOf}
					settled={settled}
				/>
			))}
		</div>
	);
}
