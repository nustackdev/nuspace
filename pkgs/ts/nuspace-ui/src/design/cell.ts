// Class recipes for a Cell shown as it is (../cell/Cell.tsx). It sits in
// the document's grid, at its reading measure, and is read, never written in:
// a quiet stack of facts, then its children as rows with the sidebar's look.

import { cn } from "@nustackdev/ui-kit";
import { docContentTrack } from "./document";

/** Everything it says, one under the other. */
export const cellBody = cn(docContentTrack, "flex flex-col gap-6");

/** Its icon and its name, and its dot. */
export const cellTitle = "flex min-w-0 items-center gap-2";
export const cellName = "min-w-0 truncate";

/** The facts: what each is on the left, what it says on the right. */
export const cellFacts = "grid grid-cols-[6rem_minmax(0,1fr)] gap-x-4 gap-y-2";
export const cellValue = "min-w-0 break-words";
export const cellWords = "flex flex-wrap gap-1";

/** A part with a title: the attributes, the args, the children. */
export const cellPart = "flex flex-col gap-2";

/** The children, a hairline apart like the sidebar's rows, their labels on the text's edge. */
export const cellChildren = "-mx-2 flex flex-col gap-px";
export const cellChild = "h-7 w-full px-2 text-lg font-normal";
export const cellChildIcon = "size-4 shrink-0 text-text-muted";
export const cellChildName = "min-w-0 flex-1 truncate";
