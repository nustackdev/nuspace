// The mobile ViewerRef component: the one plane the route shows, full width.
//
// A solo plane shows as itself, flattened for the phone (./plane/MobilePlane.tsx).
// A desk item shows its panes as pages you swipe through (./desk/MobileDesk.tsx),
// and an empty desk says so.
//
// Like desktop's desk (../main/Desk.tsx) it reports every shown plane, the
// route's and the open float's, with their params (../core/shown.ts), so the
// server ships exactly those panes. While the floating windows are minimized
// (./Floats.tsx) the screen keeps the mini player's height clear at its
// bottom.

import { EmptyState, FLOAT_TOUCH_BAR, type NodeProps, Spinner } from "@nustackdev/ui-kit";
import type { ReactNode } from "react";
import { type Route, useRoute } from "../core/router";
import { useShownPlanes } from "../core/shown";
import { useCellSpecs } from "../core/viewer";
import { mobileMissing, mobileScreen } from "../design";
import type { PaneAt } from "../desk/drag";
import { NotFound } from "../pane/NotFound";
import { MobileDesk } from "./desk/MobileDesk";
import { useFloatBar } from "./Floats";
import { MobilePlane } from "./plane/MobilePlane";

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

export function MobileViewer({ path }: NodeProps) {
	const cellSpecs = useCellSpecs(path);
	const route = useRoute();
	useShownPlanes(path);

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
				<MobileDesk viewerPath={path} route={route} cellSpecs={cellSpecs} />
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
			<MobilePlane
				key={shown.plane}
				viewerPath={path}
				planeId={shown.plane}
				cellSpecs={cellSpecs}
			/>
		</Screen>
	);
}

/** The screen's box, clear of the mini player while the floats are minimized. */
function Screen({ children }: { children: ReactNode }) {
	const bar = useFloatBar();
	return (
		<div className={mobileScreen} style={bar ? { paddingBottom: FLOAT_TOUCH_BAR } : undefined}>
			{children}
		</div>
	);
}
