// The phone's face of a slot (../slot/SlotBody.tsx): one plane, full width. The
// kit AppBar every screen wears on top (back, its title, ⋯), then the slot's
// body, scrolling inside itself. The same record, the same data and the same
// body as desktop's slot: the space store names it, its Slot node says where
// it is and why it may not draw, and its body is the viewer the rule picks
// (`SlotBody`).
//
// The header's ⋯ opens the plane menu (./plane/PlaneMenu.tsx). A desk names
// its pages itself (./desk/MobileDesk.tsx), so a page there wears no header
// (`titled` off). `data-pane` is the slot's id, so a link tapped in a cell
// navigates this screen in place, as it would its slot.
//
// A plane deleted while it is on screen turns absent, and the screen leaves
// for home, as desktop's slot does.

import type { Path } from "@nustackdev/ui-core";
import { AppBar, AppBarAction, AppBarBack } from "@nustackdev/ui-kit/touch";
import { Ellipsis } from "lucide-react";
import { useState } from "react";
import { mobilePlaneBody, mobilePlaneScroll, mobileScreen } from "../design";
import type { SlotAt } from "../desk/drag";
import { useSlotPath } from "../slot/address";
import { slotIdOf } from "../slot/id";
import { SlotBody, useLeaveWhenAbsent, useSlotHead } from "../slot/SlotBody";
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

	return (
		<section
			className={`${mobileScreen} flex-col`}
			aria-label={head.title}
			data-pane={slot}
			data-focused={active ? "" : undefined}
			data-plane-screen=""
		>
			{titled ? (
				<AppBar
					start={<AppBarBack />}
					title={head.title}
					actions={head.landed ? <MenuButton onClick={() => setMenu(true)} /> : null}
				/>
			) : null}
			<div className={mobilePlaneScroll}>
				<div className={mobilePlaneBody}>
					<SlotBody shell={shell} slot={slot} plane={planeId} />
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
