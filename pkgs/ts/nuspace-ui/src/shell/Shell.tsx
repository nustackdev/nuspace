// The shell: the sidebar beside the stage (../stage/Stage.tsx), on one ground.
// It is there from the first frame, both drawing placeholders until the tree
// lands, so the window has its layout at once.
//
// The two sit in softstone's split: the sidebar is a collapsible panel with a px
// width, so it keeps it while the window resizes and the stage takes the
// change. The split keeps the layout across reloads. Folded, the panel gets as
// thin as the rail (../sidebar/SidebarRail.tsx). It holds both and shows one by
// its own fold state, which softstone updates on every frame of a drag, so
// dragging past the minimum lands on the rail and out of it on the sidebar.
// Every way to fold goes through the one split (../sidebar/collapse.ts).
//
// Every link is an ordinary anchor whose href is where it goes. nu-ui's
// catcher on the shell's root turns a plain click into a move of the page
// (../core/open.ts), and the stage or a window of the tray follows it. Cmd,
// Shift and middle clicks, and addresses outside the app, are the browser's.
//
// Over both and outside of them is the tray (../tray/TrayLayer.tsx). What it
// covers of the stage is told to the stage in CSS (`shellStageInset`).
//
// A narrow window (`SIDEBAR_NARROW_PX`) keeps the split mounted and untouched,
// and only draws it differently: the panel held at the rail's width, the
// border gone, and the sidebar, when opened, over the stage with the scrim
// behind it and the stage inert. Escape, a click on the scrim or a navigation
// closes it. A wide window gets back the width and the fold it had.

import { type AnchorRule, History, useAnchorCatcher } from "@nustackdev/nu-ui";
import {
	ResizableHandle,
	ResizablePanel,
	ResizablePanelGroup,
	type ResizablePanelGroupHandle,
} from "@softstone/ui";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useNewPageShortcut } from "../core/addPage";
import { useAddress } from "../core/address";
import { openRule } from "../core/open";
import { useOpenList } from "../core/openList";
import {
	SIDEBAR_RAIL_PX,
	SIDEBAR_WIDTH,
	shellRoot,
	shellScrim,
	shellSideNarrowRail,
	shellSideNarrowStyle,
	shellSideOpen,
	shellSideOverlay,
	shellSideRail,
	shellSideSlot,
	shellSplitHandleNarrow,
	shellStage,
	shellStageInset,
	shellStageSlot,
} from "../design";
import { useDragScroll } from "../drag/autoscroll";
import { useDragEnter } from "../drag/payload";
import {
	bindSidebar,
	focusSidebarToggle,
	publishSidebar,
	SIDEBAR_LAYOUT_KEY,
	setSidebarOverlay,
	useSidebarNarrow,
	useSidebarOverlay,
	useSidebarShortcut,
} from "../sidebar/collapse";
import { Sidebar } from "../sidebar/Sidebar";
import { SidebarRail } from "../sidebar/SidebarRail";
import { Stage } from "../stage/Stage";
import { TrayLayer } from "../tray/TrayLayer";
import { useTitle } from "./title";

/** Also a link to what shows already closes it, which is no move. */
const follow: AnchorRule = (href, gesture, anchor, event) => {
	if (gesture === "plain") setSidebarOverlay(false);
	return openRule(href, gesture, anchor, event);
};

function closeOverlay(): void {
	setSidebarOverlay(false);
	focusSidebarToggle();
}

export function Shell() {
	const root = useRef<HTMLDivElement | null>(null);
	const split = useRef<ResizablePanelGroupHandle | null>(null);
	const narrow = useSidebarNarrow();
	const overlay = useSidebarOverlay() && narrow;

	const [main, setMain] = useState<HTMLElement | null>(null);
	const [trayInset, setTrayInset] = useState(0);
	const [trayBottom, setTrayBottom] = useState(0);

	useSidebarShortcut();
	useNewPageShortcut();
	useTitle();
	useAddress();
	useOpenList();
	useDragScroll();
	useDragEnter();
	useAnchorCatcher(root, follow);
	useEffect(() => History.subscribe(() => setSidebarOverlay(false)), []);

	// Before the first paint, so the toggle knows which way to flip from the start.
	useLayoutEffect(() => {
		bindSidebar(split);
		return () => bindSidebar(null);
	}, []);

	// From anywhere: opened by its key, the overlay leaves the focus on the body.
	useEffect(() => {
		if (!overlay) return;
		const onKey = (e: KeyboardEvent) => {
			if (e.key !== "Escape") return;
			// A menu, dialog or field takes its Escape first; a tooltip (the
			// toggle's, shown as focus lands on it) is no reason to stay.
			if (e.defaultPrevented && !onlyTooltip(e.target)) return;
			e.preventDefault();
			closeOverlay();
		};
		window.addEventListener("keydown", onKey);
		return () => window.removeEventListener("keydown", onKey);
	}, [overlay]);

	return (
		<div ref={root} className={shellRoot}>
			<ResizablePanelGroup
				ref={split}
				storageKey={SIDEBAR_LAYOUT_KEY}
				onLayout={() => publishSidebar(split.current?.isCollapsed(0) ?? false)}
			>
				<ResizablePanel
					id="shell-sidebar"
					defaultSize={`${SIDEBAR_WIDTH.DEFAULT}px`}
					minSize={`${SIDEBAR_WIDTH.MIN}px`}
					maxSize={`${SIDEBAR_WIDTH.MAX}px`}
					collapsible
					collapsedSize={`${SIDEBAR_RAIL_PX}px`}
					className={shellSideSlot}
					style={narrow ? shellSideNarrowStyle(SIDEBAR_RAIL_PX) : undefined}
				>
					<div
						className={narrow ? shellSideOverlay(overlay) : shellSideOpen}
						style={narrow ? { width: SIDEBAR_WIDTH.DEFAULT } : undefined}
					>
						<Sidebar />
					</div>
					<div className={narrow ? shellSideNarrowRail : shellSideRail}>
						<SidebarRail />
					</div>
				</ResizablePanel>
				<ResizableHandle
					aria-label="Resize sidebar"
					className={narrow ? shellSplitHandleNarrow : undefined}
					// Narrow, the edge only draws: out of the tab order and unannounced.
					{...(narrow ? { tabIndex: -1, "aria-hidden": true } : {})}
				/>
				<ResizablePanel id="shell-main" className={shellStageSlot}>
					<main
						ref={setMain}
						className={shellStage}
						style={shellStageInset(trayInset, trayBottom)}
						inert={overlay}
					>
						<Stage />
					</main>
				</ResizablePanel>
			</ResizablePanelGroup>
			<TrayLayer
				stage={main}
				inert={overlay}
				onInset={setTrayInset}
				onBottomInset={setTrayBottom}
			/>
			{overlay ? <div aria-hidden="true" className={shellScrim} onClick={closeOverlay} /> : null}
		</div>
	);
}

/**
 * Whether an Escape already taken was only a tooltip's: one is showing, no
 * menu, popover or dialog is open, and the key did not come from a field.
 */
function onlyTooltip(target: EventTarget | null): boolean {
	if (target instanceof HTMLElement && target.closest("input, textarea, [contenteditable=true]"))
		return false;
	if (!document.querySelector("[role=tooltip]")) return false;
	return !document.querySelector(
		"[role=menu], [role=dialog], [role=listbox], [data-slot=popover-content]",
	);
}
