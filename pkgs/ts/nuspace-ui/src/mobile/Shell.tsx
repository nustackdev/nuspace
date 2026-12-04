// The mobile shell's frame, the kit AppFrame: one screen, the full visible
// height and the safe areas, the dock under it as the frame's bottom bar
// (./dock/Dock.tsx: ☰, home, search, settings), and over the screen in the
// frame's overlay the disconnect banner, the tray panes (./Tray.tsx),
// the sidebar screen (./sidebar/MobileSidebar.tsx) and the toaster. The screen is the plane the
// route shows (./Stage.tsx).
//
// Like desktop, it draws before the tree lands: the viewer skeleton until the
// ViewerRef node arrives, a note once a boot runs long, a note for a real
// absence. Links go through the router's anchor rule, as on desktop, minus the
// desktop-only gestures (open to the side).

import {
	AppFrame,
	EmptyState,
	History,
	NodeView,
	Spinner,
	Toaster,
	useAfter,
	useAnchorCatcher,
} from "@nustackdev/ui-kit";
import { useEffect, useRef } from "react";
import { BOOTING_DELAY_MS, useBooted, useTypePath } from "../core/regions";
import { paneRule } from "../core/router";
import { mobileMissing, mobileRoot, mobileScreen, mobileToaster } from "../design";
import { ViewerSkeleton } from "../pane/ViewerSkeleton";
import { DisconnectBanner } from "./Banner";
import { Dock } from "./dock/Dock";
import { MobileSidebar } from "./sidebar/MobileSidebar";
import { MobileTray } from "./Tray";

export function MobileShell() {
	const stage = useTypePath("ViewerRef");
	const rootRef = useRef<HTMLDivElement | null>(null);
	const booted = useBooted();
	const slow = useAfter(!booted, BOOTING_DELAY_MS);
	useAnchorCatcher(rootRef, paneRule);
	// A reload while the sidebar was open, or cells edited, lands on that
	// entry with nothing under it: the marks dropped in place.
	useEffect(() => {
		History.settleMarks();
	}, []);

	return (
		<AppFrame
			ref={rootRef}
			className={mobileRoot}
			data-shell="mobile"
			bottomBar={<Dock />}
			overlay={
				<>
					<DisconnectBanner />
					{stage ? <MobileTray stagePath={stage} /> : null}
					<MobileSidebar />
					<Toaster className={mobileToaster} />
				</>
			}
		>
			{stage ? (
				<NodeView path={stage} />
			) : booted ? (
				<EmptyState className={mobileMissing}>no stage on the tree</EmptyState>
			) : slow ? (
				<EmptyState
					className={mobileMissing}
					icon={<Spinner size="lg" tone="neutral" label="Booting" />}
					description="First boot takes a little longer while everything gets ready. Almost there!"
				>
					Booting your space
				</EmptyState>
			) : (
				<div className={mobileScreen}>
					<ViewerSkeleton />
				</div>
			)}
		</AppFrame>
	);
}
