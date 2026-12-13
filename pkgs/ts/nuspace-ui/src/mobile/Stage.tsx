// The phone stage, the mobile ShellRef component: the one plane the route
// shows, full width.
//
// A solo plane shows as its slot's phone face (./MobileSlot.tsx). A desk item
// shows its slots, swiped through one at a time (./desk/MobileDesk.tsx), and
// an empty desk says so.
//
// Like desktop's stage (../stage/Stage.tsx) it reports every shown slot with
// its params (../slot/shown.ts), so the server keeps exactly those slots: the
// route's alone, as the phone keeps no trays (./App.tsx).

import { EmptyState, type NodeProps, Spinner } from "@nustackdev/ui-kit";
import type { ReactNode } from "react";
import { usePathUrls } from "../core/paths";
import { type Route, useRoute } from "../core/router";
import { mobileMissing, mobileScreen } from "../design";
import type { SlotAt } from "../desk/drag";
import { NotFound } from "../slot/NotFound";
import { useShownSlots } from "../slot/shown";
import { MobileDesk } from "./desk/MobileDesk";
import { MobileSlot } from "./MobileSlot";

/** The plane the screen shows for a route, and where it sits; null for none. */
export function shownPlane(route: Route): { plane: string; at: SlotAt } | null {
	if (route.kind === "solo") return { plane: route.plane, at: { kind: "solo" } };
	if (route.kind === "item" && route.focus)
		return {
			plane: route.focus,
			at: { kind: route.item.kind, desk: route.desk, item: route.item.id },
		};
	return null;
}

export function MobileStage({ path }: NodeProps) {
	const route = useRoute();
	useShownSlots(path);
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
				<MobileDesk shell={path} route={route} />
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
			<MobileSlot key={shown.plane} shell={path} planeId={shown.plane} at={shown.at} />
		</Screen>
	);
}

/** The screen's box. */
function Screen({ children }: { children: ReactNode }) {
	return <div className={mobileScreen}>{children}</div>;
}
