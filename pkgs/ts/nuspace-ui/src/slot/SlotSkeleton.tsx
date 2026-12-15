// A plane on the way: a few cells as kit `Skeleton` bars, on the grid the
// real plane uses. One component for both waits, the boot (before the
// shell is on the tree) and a slot opening (before its plane draws), so the
// two look the same. No title bar: a plane is named in its slot's header
// (the phone's app bar), not over its cells.
//
// Its bars hold their fire for the kit's skeleton delay (the kit `Skeleton`
// default), so a plane that lands fast never flashes it, and show at once
// when they take over from another skeleton.

import { Skeleton } from "@nustackdev/ui-kit";
import { docColumn, docRow, docSkeleton, docSkeletonCell } from "../design";

/** Line widths per placeholder cell: a paragraph, a short line, a paragraph. */
const CELLS = [["w-full", "w-11/12", "w-2/3"], ["w-1/3"], ["w-full", "w-3/4"]];

export function SlotSkeleton() {
	return (
		<div className={docSkeleton} aria-busy="true" data-viewer-skeleton="">
			<div className={docColumn()}>
				{CELLS.map((lines, i) => (
					// biome-ignore lint/suspicious/noArrayIndexKey: placeholders have no identity
					<div key={i} className={docRow}>
						<div className={docSkeletonCell}>
							{lines.map((width, j) => (
								// biome-ignore lint/suspicious/noArrayIndexKey: placeholders have no identity
								<Skeleton key={j} shape="text" className={width} />
							))}
						</div>
					</div>
				))}
			</div>
		</div>
	);
}
