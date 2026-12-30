// A Page on the way: a few Blocks as softstone `Skeleton` bars, on the grid the real
// Page uses, so nothing moves sideways when it lands. One for both waits, the
// boot and a Page opening, so the two look the same.
//
// Its bars hold off for softstone's skeleton delay, so a Page that lands fast
// never flashes them, and show at once when they take over from another
// skeleton.

import { Skeleton } from "@softstone/ui";
import { docColumn, docRow, docSkeleton, docSkeletonBlock } from "../design";

/** Line widths per placeholder Block: a paragraph, a short line, a paragraph. */
const BLOCKS = [["w-full", "w-11/12", "w-2/3"], ["w-1/3"], ["w-full", "w-3/4"]];

export function PageSkeleton() {
	return (
		<div className={docSkeleton} aria-busy="true" data-page-skeleton="">
			<div className={docColumn()}>
				{BLOCKS.map((lines, i) => (
					// biome-ignore lint/suspicious/noArrayIndexKey: placeholders have no identity
					<div key={i} className={docRow}>
						<div className={docSkeletonBlock}>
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
