// What the ⋯ on a plane's header opens (and on a desk's, for the slot on
// screen): the plane menu every desktop slot draws (../../menu/PlaneMenuItems.tsx),
// in a kit DropdownMenu, which the kit draws as a bottom sheet on the phone.
// The same head, facts, run, links, opens and actions, with the phone's own
// policy: no desktop rows (Open to the side, Open in tray), no Close, no view
// group, no key hints, and a delete that asks first.
//
// The props are the slot's (../../slot/menu.ts): every action a SpaceRef core
// op, as on desktop. Rename... and Change icon... open the plane dialog
// (../../menu/PlaneDialog.tsx, mounted by ../App.tsx), a bottom sheet too.
// Delete asks first (../remove.ts), then toasts an Undo; the screen then
// leaves for home, as it does for any plane that goes. Add plane inside opens
// the add menu for a child (../sidebar/AddPlaneMenu.tsx). Edit cells, where
// the PlaneRef draws cells, enters the mode where a tap on a cell opens its
// options (./editing.ts).

import type { Path } from "@nustackdev/ui-core";
import { DropdownMenu, DropdownMenuContent } from "@nustackdev/ui-kit";
import { planeMenu } from "../../design";
import type { SlotAt } from "../../desk/drag";
import { type Place, PlaneMenuItems, type PlaneMenuProps } from "../../menu/PlaneMenuItems";
import { dropdownTouchParts } from "../../menu/parts";
import { usePlaneOffers } from "../../plane/phone/PhonePlane";
import { slotIdOf } from "../../slot/id";
import { deleteFromSlot, useSlotMenu } from "../../slot/menu";
import { TITLE_FALLBACK } from "../../slot/titles";
import { spaceNode } from "../../space/store";
import { confirmPlaneDelete } from "../remove";
import { editCells } from "./editing";

export function PlaneMenu({
	shell,
	planeId,
	place,
	open,
	onOpenChange,
}: {
	shell: Path;
	planeId: string;
	/** Where the plane shows: solo, or a desk's plane item or strip. */
	place: Place;
	open: boolean;
	onOpenChange: (open: boolean) => void;
}) {
	const menu = usePhoneMenu(shell, planeId, place);
	return (
		<DropdownMenu open={open} onOpenChange={onOpenChange}>
			<DropdownMenuContent
				className={planeMenu}
				aria-label={menu.title || TITLE_FALLBACK}
				data-plane-menu={planeId}
			>
				<PlaneMenuItems parts={dropdownTouchParts} {...menu} />
			</DropdownMenuContent>
		</DropdownMenu>
	);
}

/** Where a phone place sits, for the slot's menu: its desk is the route's, not needed here. */
function atOf(place: Place): SlotAt {
	return place === "strip" || place === "item"
		? { kind: place === "item" ? "plane" : "strip", desk: "", item: "" }
		: { kind: "solo" };
}

/** The slot's plane menu with the phone's policy. */
function usePhoneMenu(shell: Path, planeId: string, place: Place): PlaneMenuProps {
	const slot = slotIdOf(planeId);
	const menu = useSlotMenu({ shell, at: atOf(place), slot, plane: planeId });
	const offers = usePlaneOffers(shell, slot, planeId);
	const remove = menu.remove
		? () => {
				const node = spaceNode(planeId);
				const title = node?.title || planeId;
				void confirmPlaneDelete(title).then((yes) => {
					if (yes) deleteFromSlot(planeId, node?.parent ?? "", title);
				});
			}
		: null;
	const edit = offers.cells && menu.viewer === "plane" ? () => editCells(planeId) : undefined;
	return { ...menu, place, close: undefined, view: undefined, remove, editCells: edit };
}
