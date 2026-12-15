// One slot: a record, drawn. The same component for every place a plane
// shows: solo, a plane item, a strip's column, a tray and the phone's
// screens. Its header on top (the trail down to the plane's icon and name,
// the actions), the plane under it in its body.
//
// A slot is a record, not a component of its own kind: the plane it shows,
// its params, its run and its viewer override. Everything it draws is a
// picture of data it does not own:
//
//   the space store   the plane's name, icon and classes, its trail's nodes
//                     (../space/store.ts), fed by the slot driver
//   the Slot node     its plane and trail by id, its fallback, the
//                     explorer's facts (./state.ts)
//   the slot's ui     what the plane's prog draws (./address.ts)
//
// The body is picked by data (./viewer.ts): the override, else a plane that
// draws itself gets its PlaneRef (./PlaneBody.tsx), any other the explorer.
// When the device says the plane cannot be drawn (`set_fallback`) the
// fallback stands in its place with Open in explorer (./Fallback.tsx): a
// broken plane is never a blank slot.
//
// Its menu is the plane's (./menu.ts), every write a SpaceRef core op. A
// slot whose plane turned absent leaves: a solo plane goes home, a desk item
// is pruned by the server; in the tray it drops quietly, had or not (one
// restored on load may name a plane gone since).
//
// Where it sits (`at`) is solo, a plane item, a strip's or the tray. In a
// strip a click focuses it (per tab, never stored), and the focused slot's
// name is the bright one (`data-focused`), the others dimmed. `data-pane`
// is the slot's id (./id.ts): the shell's link rule finds the slot a link
// was clicked in by it and navigates it in place (../core/open.ts).
//
// Solo and as a plane item the slot is the stage's scroller: while the
// tray's side panel is open over the stage, the plane moves only as far as
// the panel needs (`--tray-inset`, set by ../shell/Shell.tsx). Every body
// pads its bottom by the tray's bottom panes (`--tray-bottom`).

import type { Path } from "@nustackdev/ui-core";
import { ScrollArea } from "@nustackdev/ui-kit";
import { type ReactNode, useCallback, useMemo, useRef } from "react";
import { focusPane } from "../core/router";
import { paneBody, paneBodyInset, paneBodyScroll, paneBodyViewport, shellPane } from "../design";
import type { SlotAt } from "../desk/drag";
import { DESKTOP_MOVES } from "../desk/open";
import type { PlaneHandle } from "../plane/base/api";
import { useSlotPath } from "./address";
import { type SlotHost, SlotHostContext } from "./host";
import type { SlotId } from "./id";
import { SlotBody, type SlotHead, useLeaveWhenAbsent, useSlotHead } from "./SlotBody";
import { SlotHeader } from "./SlotHeader";

export type { SlotHead };

const SOLO: SlotAt = { kind: "solo" };

export function Slot({
	shell,
	at = SOLO,
	slot,
	plane,
	focused,
	header,
}: {
	/** The ShellRef node: every Slot node and every slot's ui hang under it. */
	shell: Path;
	/** Where the slot sits: what its header drags as, what a click and close do. */
	at?: SlotAt;
	slot: SlotId;
	/** The plane it shows. */
	plane: string;
	focused: boolean;
	/** Drawn in place of the desktop header, with the slot's head: a tray's, the phone's. */
	header?: (head: SlotHead) => ReactNode;
}) {
	const path = useSlotPath(shell, slot);
	const head = useSlotHead(shell, at, slot, plane);
	const menu = useMemo(() => ({ ...head.menu, desktop: DESKTOP_MOVES }), [head.menu]);
	useLeaveWhenAbsent(path, at, slot, plane, head.landed);

	// Capture, so a click that a cell handles and stops still moves focus.
	// Only a strip has focus to move; a tray is always focused.
	const [deskId, itemId] = at.kind === "strip" ? [at.desk, at.item] : ["", ""];
	const claim = useCallback(() => {
		if (deskId) focusPane(deskId, itemId, plane);
	}, [deskId, itemId, plane]);
	// The stage's scroller: solo or a plane item, clear of the tray's side panel.
	const inset = at.kind === "solo" || at.kind === "plane";
	// What the PlaneRef drives in the slot: its scroller, a press in its body.
	const viewport = useRef<HTMLDivElement | null>(null);
	const handle = useRef<PlaneHandle | null>(null);
	const host = useMemo<SlotHost>(() => ({ focused, active: true, viewport, handle }), [focused]);

	return (
		<section
			className={shellPane}
			aria-label={head.title}
			data-pane={slot}
			data-focused={focused ? "" : undefined}
			onPointerDownCapture={claim}
		>
			{header ? (
				header({ ...head, menu })
			) : (
				<SlotHeader
					at={at}
					planeId={plane}
					title={head.title}
					icon={head.icon}
					trail={head.trail}
					focused={focused}
					onClose={head.close}
					menu={menu}
				/>
			)}
			<ScrollArea
				className={paneBodyScroll}
				viewportClassName={paneBodyViewport}
				viewportRef={viewport}
			>
				{/* A press off the cells starts a box selection over them. */}
				<div
					className={inset ? paneBodyInset : paneBody}
					onPointerDown={(e) => handle.current?.press(e)}
				>
					<SlotHostContext.Provider value={host}>
						<SlotBody shell={shell} slot={slot} plane={plane} close={head.close} />
					</SlotHostContext.Provider>
				</div>
			</ScrollArea>
		</section>
	);
}
