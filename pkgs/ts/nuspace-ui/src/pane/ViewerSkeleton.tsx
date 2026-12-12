// A plane on the way: a few cells as kit `Skeleton` bars, on the grid the
// real plane uses. One component for both waits, the boot (before the
// viewer is on the tree) and a plane switch (before its `set_head` and
// `set_order`, `set_loaded` and the loaded rows land), so the two look the same. No title bar: a plane is
// named in its pane's header (the phone's app bar), not over its cells.
//
// It holds its fire for the kit's skeleton delay (`useSkeletonDelay`), so a
// plane that lands fast never flashes it, and shows at once when it takes
// over from another skeleton.

import { Skeleton, useSkeletonDelay } from "@nustackdev/ui-kit";
import { docColumn, docRow, docSkeleton, docSkeletonCell } from "../design";

/** Line widths per placeholder cell: a paragraph, a short line, a paragraph. */
const CELLS = [["w-full", "w-11/12", "w-2/3"], ["w-1/3"], ["w-full", "w-3/4"]];

export function ViewerSkeleton() {
	const shown = useSkeletonDelay();
	return (
		<div className={docSkeleton} aria-busy="true" data-viewer-skeleton="">
			{shown ? (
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
			) : null}
		</div>
	);
}
