// One column of a strip: its panes on top of each other, each its share of the
// height. A pane is named by the Cell it shows.
//
// Its width: the stage's full width when it is the only column, else the px it
// has (at least `MIN_WIDTH`), else two thirds of the stage (`deskColumnWidth`).
// The window never changes the width it has.
//
// The handle of its width sits on its right edge, one for the shares on each
// border between two panes (./Resize.tsx). A drag starts from what is drawn,
// previews here and writes the desk once, on release.

import { type ReactNode, useRef, useState } from "react";
import { changeDesk } from "../core/desks";
import type { Column as ColumnShape } from "../core/wire";
import { deskColumn, deskColumnWidth, deskPane } from "../design";
import { MIN_WIDTH, setShares, setWidth, shown } from "./model";
import { ColumnHandle, ShareHandle } from "./Resize";
import { resizeShares } from "./sizes";

/** What stays free beside the widest column, px, so its handle does. */
const EDGE = 6;

/** A stored width as drawn: never under `MIN_WIDTH`. */
function drawn(width: number | undefined): number | undefined {
	return width === undefined ? undefined : Math.max(width, MIN_WIDTH);
}

export function Column({
	desk,
	item,
	column,
	only,
	last,
	focus,
	viewer,
	onPress,
	onClick,
}: {
	/** The desk and the strip the column is in. */
	desk: string;
	item: string;
	column: ColumnShape;
	/** The strip's only column: the full width, no width handle. */
	only: boolean;
	/** The row's last column. */
	last: boolean;
	/** The Cell of the pane that has the focus. */
	focus: string;
	/** The Viewer of a Cell on this desk. */
	viewer: (cell: string) => ReactNode;
	/** The pane of a Cell is pressed, and clicked. */
	onPress: (cell: string) => void;
	onClick: (cell: string) => void;
}) {
	const ref = useRef<HTMLDivElement | null>(null);
	const [livePx, setLivePx] = useState<number | null>(null);
	const [liveShares, setLiveShares] = useState<number[] | null>(null);
	const cells = column.panes.map((p) => shown(p).cell);
	const first = cells[0] ?? "";
	const shares = liveShares ?? column.panes.map((p) => p.share);

	// The width drawn as a width drag starts, and the most it may get.
	const from = useRef<{ px: number; most: number } | null>(null);
	const widthAt = (delta: number): number => {
		from.current ??= {
			px: ref.current?.offsetWidth ?? 0,
			most:
				(ref.current?.closest<HTMLElement>("[data-slot=scroll-area]")?.clientWidth ?? Infinity) -
				EDGE,
		};
		const { px, most } = from.current;
		return Math.round(Math.max(MIN_WIDTH, Math.min(px + delta, most)));
	};
	const widthDone = (delta: number) => {
		const next = widthAt(delta);
		from.current = null;
		setLivePx(null);
		if (next !== column.width) changeDesk(desk, (d) => setWidth(d, item, first, next));
	};

	// The shares, and the height they divide, taken as a share drag starts.
	const start = useRef<{ from: number[]; room: number } | null>(null);
	const shareAt = (index: number, delta: number): number[] => {
		start.current ??= {
			from: column.panes.map((p) => p.share),
			room: ref.current?.clientHeight ?? 0,
		};
		return resizeShares(start.current.from, index, delta, start.current.room);
	};
	const shareDone = (index: number, delta: number) => {
		const next = shareAt(index, delta);
		const from = start.current?.from ?? [];
		start.current = null;
		setLiveShares(null);
		if (next.some((s, i) => Math.abs(s - from[i]) > 1e-6))
			changeDesk(desk, (d) => setShares(d, item, first, next));
	};

	return (
		<div
			ref={ref}
			className={deskColumn}
			style={{ width: livePx ?? deskColumnWidth(only ? null : drawn(column.width)) }}
			data-column=""
		>
			{cells.map((cell, i) => (
				<div
					key={cell}
					className={deskPane}
					style={{ flexGrow: shares[i] }}
					data-focused={cell === focus ? "" : undefined}
					// Capture, so a press that a Block handles and stops still moves the focus.
					onPointerDownCapture={() => onPress(cell)}
					onClickCapture={() => onClick(cell)}
				>
					{viewer(cell)}
					{i < cells.length - 1 ? (
						<ShareHandle
							onLive={(delta) => setLiveShares(shareAt(i, delta))}
							onDone={(delta) => shareDone(i, delta)}
						/>
					) : null}
				</div>
			))}
			{only ? null : (
				<ColumnHandle
					last={last}
					onLive={(delta) => setLivePx(widthAt(delta))}
					onDone={widthDone}
				/>
			)}
		</div>
	);
}
