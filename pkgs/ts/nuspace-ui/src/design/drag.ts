// The look of a drag.

import { cn } from "@nustackdev/ui-kit";

/**
 * What every drag shows under the pointer: a small chip of the icon and title,
 * like a sidebar row, in place of the browser's snapshot of what was grabbed.
 * Drawn off screen just long enough to be taken.
 */
export const dragChip = cn(
	"pointer-events-none fixed top-0 -left-[1000px] flex h-7 max-w-30 items-center gap-2",
	"rounded-md bg-bg-elevated px-2 text-sm text-text-primary shadow-raised",
	"[&>*:first-child]:mr-0 [&>*:first-child]:shrink-0 [&_svg]:size-4",
);
