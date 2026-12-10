// Plane icon class recipes: the button beside the title, and a tab's icon.
//
// The icon itself is the kit's `Icon`, and the picker the kit's
// `IconPickerContent`; what is left here is where nuspace puts them.
//
// Source docs (do not paraphrase without re-reading):
//   go/projects/nustackdev/design/palette.md        §2.2 text tiers

import { cn } from "@nustackdev/ui-kit";

/* ============================== Beside the title ======================== */

/**
 * The icon, a button that opens the picker. It sits in the title's line
 * (`docTitleLine`), not out in the gutter: the 32 glyph in a 40 square, the
 * square pulled 4 left (`-ml-1`, into the gutter's inner air) so the glyph
 * starts on the content track's edge, the text edge every cell has, and the
 * title follows it. `mt-px` centres it on the title's first line. Muted like
 * the rail's; an emoji keeps its own colours.
 */
export const docPlaneIcon = cn(
	"-ml-1 mt-px flex size-10 shrink-0 cursor-default items-center justify-center self-start rounded-md text-text-muted",
	"transition-colors duration-fast ease-out hover:bg-doc-hover active:bg-doc-active",
	"focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring",
	"data-[state=open]:bg-doc-active",
);

/** A tab's icon, before its title. */
export const tabIcon = "mr-1.5 text-text-muted";
