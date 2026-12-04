// The phone stage, the mobile ViewerRef component: the one plane the route
// shows, full width.
//
// A solo plane shows as itself, flattened for the phone (./plane/MobilePlane.tsx).
// A desk item shows its panes, swiped through one at a time (./desk/MobileDesk.tsx),
// and an empty desk says so.
//
// Like desktop's stage (../stage/Stage.tsx) it reports every shown plane, the
// route's and the open tray's, with their params (../core/shown.ts), so the
// server ships exactly those panes. While the tray panes are minimized
// (./Tray.tsx) the screen keeps the mini player's height clear at its
// bottom.

import { EmptyState, type NodeProps, Spinner, TRAY_TOUCH_BAR } from "@nustackdev/ui-kit";
import type { ReactNode } from "react";
import { usePathUrls } from "../core/paths";
import { type Route, useRoute } from "../core/router";
import { useShownPlanes } from "../core/shown";
import { useCellSpecs } from "../core/stage";
import { mobileMissing, mobileScreen } from "../design";
import type { PaneAt } from "../desk/drag";
import { NotFound } from "../pane/NotFound";
import { MobileDesk } from "./desk/MobileDesk";
import { MobilePlane } from "./plane/MobilePlane";
import { useTrayBar } from "./Tray";

/** The plane the screen shows for a route, and where it sits; null for none. */
export function shownPlane(route: Route): { plane: string; at: PaneAt } | null {
	if (route.kind === "solo") return { plane: route.plane, at: { kind: "solo" } };
	if (route.kind === "item" && route.focus)
		return {
			plane: route.focus,
			at: { kind: route.item.kind, desk: route.desk, item: route.item.id },
		};
	return null;
}

export function MobileStage({ path }: NodeProps) {
	const cellSpecs = useCellSpecs(path);
	const route = useRoute();
	useShownPlanes(path);
	usePathUrls(path);

	if (route.kind === "missing") {
		return (
			<Screen>
				<NotFound what={route.what} />
			</Screen>
		);
	}
	if (route.kind === "desk") {
		return (
			<Screen>
				<EmptyState className={mobileMissing} description="Add planes to it on desktop.">
					{route.name} is empty
				</EmptyState>
			</Screen>
		);
	}
	if (route.kind === "item") {
		return (
			<Screen>
				<MobileDesk stagePath={path} route={route} cellSpecs={cellSpecs} />
			</Screen>
		);
	}
	const shown = shownPlane(route);
	if (!shown) {
		return (
			<Screen>
				<EmptyState className={mobileMissing} icon={<Spinner size="lg" tone="neutral" />} />
			</Screen>
		);
	}
	return (
		<Screen>
			<MobilePlane key={shown.plane} stagePath={path} planeId={shown.plane} cellSpecs={cellSpecs} />
		</Screen>
	);
}

/** The screen's box, clear of the mini player while the trays are minimized. */
function Screen({ children }: { children: ReactNode }) {
	const bar = useTrayBar();
	return (
		<div className={mobileScreen} style={bar ? { paddingBottom: TRAY_TOUCH_BAR } : undefined}>
			{children}
		</div>
	);
}
