// A strip on a Page: its columns side by side at their shares, the Blocks of
// each on top of each other, drawn as in any row (`renderBlock`).
//
// The columns are the kit's resizable group. Dragging a handle between two
// previews here, and on release hands the new shares up (`onResize`). The
// shares the Page sends are what the group shows: when others come, from this
// window or another one, they are laid on it, and nothing is sent back.
//
// Where nothing can be moved there are no handles.
//
// A strip itself is not dragged: its Blocks are, one at a time, and the
// keyboard moves it as one row.

import {
	ResizableHandle,
	ResizablePanel,
	ResizablePanelGroup,
	type ResizablePanelGroupHandle,
} from "@nustackdev/ui-kit";
import { Fragment, type ReactNode, useEffect, useRef } from "react";
import {
	docStrip,
	docStripColumn,
	docStripDrop,
	docStripGroup,
	docStripHandle,
} from "../../design";
import { LAYOUT_COLUMN, LAYOUT_ROW } from "./drag";
import { type DrawnRow, rowKey, sameShares, sharesOf } from "./model";

/** The narrowest a column may be dragged to, percent of the strip. */
const MIN_COLUMN = 15;

export function Strip({
	drawn,
	bare,
	resizable,
	dropAbove,
	renderBlock,
	onResize,
}: {
	drawn: DrawnRow;
	/** Its Blocks have no gutters, which else part the columns. */
	bare: boolean;
	/** Its columns can be made wider. */
	resizable: boolean;
	/** A drop would land right above it. */
	dropAbove: boolean;
	/** One Block, and anything drawn after it (an input line). */
	renderBlock: (id: string) => ReactNode;
	/** The columns resized: their new shares, summing to 1. */
	onResize: (shares: number[]) => void;
}) {
	const { key, row, columns } = drawn;
	const group = useRef<ResizablePanelGroupHandle | null>(null);
	const shares = columns.map((c) => c.share);
	const latest = useRef(shares);
	latest.current = shares;
	/** The Page's own shares are being laid on the group, which tells of them too. */
	const laying = useRef(false);
	const sharesKey = shares.join(",");

	// biome-ignore lint/correctness/useExhaustiveDependencies: the shares are compared by their key.
	useEffect(() => {
		const g = group.current;
		if (!g || sameShares(sharesOf(g.getLayout()), latest.current)) return;
		laying.current = true;
		g.setLayout(latest.current.map((s) => s * 100));
		laying.current = false;
	}, [sharesKey]);

	return (
		// With one Block left in it, that Block has the row to itself and says so.
		<div className={docStrip} {...(row.kind === "strip" ? { [LAYOUT_ROW]: rowKey(row) } : null)}>
			{dropAbove ? <span className={docStripDrop(bare)} /> : null}
			<ResizablePanelGroup
				ref={group}
				orientation="horizontal"
				className={docStripGroup(bare)}
				onLayout={(sizes) => {
					const next = sharesOf(sizes);
					if (!laying.current && !sameShares(next, latest.current)) onResize(next);
				}}
			>
				{/* Flat: the group reads its panels and handles off its direct children. */}
				{columns.flatMap((column, k) => [
					k > 0 && resizable ? (
						<ResizableHandle
							key={`handle-${column.key}`}
							className={docStripHandle}
							// Not a press for a box selection.
							onPointerDown={(e) => e.stopPropagation()}
						/>
					) : null,
					<ResizablePanel
						key={column.key}
						id={`strip-${key}-${column.key}`}
						defaultSize={column.share * 100}
						minSize={MIN_COLUMN}
						className={docStripColumn}
						{...{ [LAYOUT_COLUMN]: k }}
					>
						{column.blocks.map((id) => (
							<Fragment key={id}>{renderBlock(id)}</Fragment>
						))}
					</ResizablePanel>,
				])}
			</ResizablePanelGroup>
		</div>
	);
}
