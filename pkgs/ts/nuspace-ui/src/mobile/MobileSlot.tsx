// The phone's face of a slot (../slot/SlotBody.tsx): one plane, full width. The
// kit AppBar every screen wears on top (back, its title, ⋯), then the slot's
// body, scrolling inside itself. The same record, the same data and the same
// body as desktop's slot: the space store names it, its Slot node says where
// it is and why it may not draw, and its body is the viewer the rule picks
// (`SlotBody`).
//
// The header's ⋯ opens the plane menu (./plane/PlaneMenu.tsx), and its +,
// where the PlaneRef takes an add, the add menu its phone face holds
// (../plane/phone/PhonePlane.tsx). While the plane's cells are edited
// (./plane/editing.ts) the header turns to the mode: "Edit cells", Done on
// the right, no back (`EditHeader`). A desk names its pages itself
// (./desk/MobileDesk.tsx), so a page there wears no header (`titled` off).
//
// It hosts the PlaneRef as desktop's slot does (../slot/host.ts): its own
// scroller is the one the plane's Viewport drives and a List anchors,
// and `active` says whether it is the plane on screen. `data-pane` is the slot's id, so a link tapped in a cell
// navigates this screen in place, as it would its slot.
//
// A plane deleted while it is on screen turns absent, and the screen leaves
// for home, as desktop's slot does.

import type { Path } from "@nustackdev/ui-core";
import { AppBar, AppBarAction, AppBarBack } from "@nustackdev/ui-kit/touch";
import { Ellipsis, Plus } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { mobilePlaneBody, mobilePlaneScroll, mobileScreen } from "../design";
import type { SlotAt } from "../desk/drag";
import type { PlaneHandle } from "../plane/base/api";
import { usePlaneOffers } from "../plane/phone/PhonePlane";
import { useSlotPath } from "../slot/address";
import { type SlotHost, SlotHostContext } from "../slot/host";
import { slotIdOf } from "../slot/id";
import { SlotBody, useLeaveWhenAbsent, useSlotHead } from "../slot/SlotBody";
import { openAddCell } from "./addCell";
import { doneEditing, useEditing } from "./plane/editing";
import { PlaneMenu } from "./plane/PlaneMenu";

const SOLO: SlotAt = { kind: "solo" };

export function MobileSlot({
	shell,
	planeId,
	at = SOLO,
	active = true,
	titled = true,
}: {
	/** The ShellRef node: every slot hangs under it. */
	shell: Path;
	planeId: string;
	at?: SlotAt;
	/** Whether it is the plane on screen: a desk's other pages are not. */
	active?: boolean;
	/** Whether it wears its own header: a desk's header names its pages instead. */
	titled?: boolean;
}) {
	const slot = slotIdOf(planeId);
	const head = useSlotHead(shell, at, slot, planeId);
	useLeaveWhenAbsent(useSlotPath(shell, slot), at, slot, planeId, head.landed);
	const [menu, setMenu] = useState(false);
	const offers = usePlaneOffers(shell, slot, planeId);
	const editing = useEditing() === planeId && active;
	const viewport = useRef<HTMLDivElement | null>(null);
	const handle = useRef<PlaneHandle | null>(null);
	const host = useMemo<SlotHost>(() => ({ focused: active, active, viewport, handle }), [active]);

	return (
		<section
			className={`${mobileScreen} flex-col`}
			aria-label={head.title}
			data-pane={slot}
			data-focused={active ? "" : undefined}
			data-plane-screen=""
		>
			{titled && editing ? (
				<EditHeader />
			) : titled ? (
				<AppBar
					start={<AppBarBack />}
					title={head.title}
					actions={
						head.landed ? (
							<>
								{offers.adds && active ? <AddCellButton /> : null}
								<MenuButton onClick={() => setMenu(true)} />
							</>
						) : null
					}
				/>
			) : null}
			<div ref={viewport} className={mobilePlaneScroll}>
				<div className={mobilePlaneBody}>
					<SlotHostContext.Provider value={host}>
						<SlotBody shell={shell} slot={slot} plane={planeId} />
					</SlotHostContext.Provider>
				</div>
			</div>
			{titled ? (
				<PlaneMenu
					shell={shell}
					planeId={planeId}
					place="solo"
					open={menu}
					onOpenChange={setMenu}
				/>
			) : null}
		</section>
	);
}

/**
 * The header while cells are edited, a plane's or a desk's: what the mode is,
 * what a tap does now, and Done to leave it. No back: Done is the way out,
 * and the system back leaves it too.
 */
export function EditHeader() {
	return (
		<AppBar
			title="Edit cells"
			subtitle="Tap a cell for its options"
			actions={<AppBarAction label="Done" onClick={doneEditing} data-edit-done="" />}
		/>
	);
}

/** The + that opens the add cell menu (../plane/membership/AddCellMenu.tsx). */
function AddCellButton() {
	return <AppBarAction label="Add cell" icon={<Plus />} data-add-cell="" onClick={openAddCell} />;
}

/** The ⋯ that opens a plane's menu (./plane/PlaneMenu.tsx). */
export function MenuButton({ onClick }: { onClick: () => void }) {
	return (
		<AppBarAction
			label="Plane menu"
			icon={<Ellipsis />}
			data-plane-menu-button=""
			onClick={onClick}
		/>
	);
}
