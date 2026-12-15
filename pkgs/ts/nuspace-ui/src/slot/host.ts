// What a slot hands the PlaneRef it hosts: the parts of the slot a plane
// drives without owning them. Each face of a slot (./Slot.tsx desktop's and
// the tray's, ../mobile/MobileSlot.tsx the phone's) provides one around its
// body; the PlaneRef reads it (../plane/base/PlaneRef.tsx).
//
//   focused   the slot is the focused one: an empty plane takes the caret
//   active    the phone's: the plane on screen, the one its + adds to
//   viewport  the slot's scroller: the plane's Viewport reads and drives it,
//             a List anchors it
//   handle    filled by the plane: a press anywhere in the slot's body can
//             start a box selection over its cells

import { createContext, type RefObject, useContext } from "react";
import type { PlaneHandle } from "../plane/base/api";

export type SlotHost = {
	focused: boolean;
	active: boolean;
	viewport: RefObject<HTMLElement | null>;
	handle: RefObject<PlaneHandle | null>;
};

const NONE: SlotHost = {
	focused: false,
	active: true,
	viewport: { current: null },
	handle: { current: null },
};

export const SlotHostContext = createContext<SlotHost>(NONE);

/** The slot hosting this plane, a detached one outside any. */
export function useSlotHost(): SlotHost {
	return useContext(SlotHostContext);
}
