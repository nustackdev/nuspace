// The desk screen: one desk item, its panes, swiped through one at a time, in
// reading order (column by column, top to bottom). The layout stays as saved:
// the phone only reads it. Switching item goes through the sidebar.
//
// On top the kit AppBar every screen wears: the desk's name as
// the title, and under it the pane on screen and where the pager stands,
// "Jobs · 2/5", the counter following a swipe as it moves. A plane item is
// one pane: its title alone. On the right the ⋯, the plane menu of the pane
// on screen (../plane/PlaneMenu.tsx). Panes turn by swipe only: no buttons.
//
// The pager is the kit Pager, each pane a slot's phone face
// (../MobileSlot.tsx) scrolling up and down inside itself: the
// browser's own sideways scroll with snapping, panes drawn lazily around the
// one on screen.
//
// The pane on screen is the item's focused pane, as a click on a pane is on
// desktop: a swipe that settles focuses its pane through the router, so the
// header and the tab title follow it, and a focus that moves from elsewhere (a
// link followed inside a pane, a pane asked for again) brings its pane on
// screen. The counter follows the finger before the swipe settles (the
// pager's preview). Only the pane on screen takes an added cell. While its
// cells are edited (../plane/editing.ts) the pager holds on its pane, no
// swipe, and the header turns to the mode's (../plane/MobilePlane.tsx
// `EditHeader`).

import type { Path } from "@nustackdev/ui-core";
import { AppBar, AppBarBack, Pager } from "@nustackdev/ui-kit/touch";
import { useLayoutEffect, useMemo, useState } from "react";
import { usePlaneLooks } from "../../core/looks";
import { focusPane, type Route } from "../../core/router";
import { mobileDesk } from "../../design";
import { useSpaceNode } from "../../space/store";
import { MenuButton, MobileSlot } from "../MobileSlot";
import { useEditing } from "../plane/editing";
import { EditHeader } from "../plane/MobilePlane";
import { PlaneMenu } from "../plane/PlaneMenu";
import { paneCount, paneIndexOf, panesOf } from "./model";

export function MobileDesk({
	shell,
	route,
}: {
	shell: Path;
	route: Extract<Route, { kind: "item" }>;
}) {
	const { desk, item, focus } = route;
	const panes = useMemo(() => panesOf(item), [item]);
	const planes = useMemo(() => panes.map((p) => p.plane), [panes]);
	const focused = paneIndexOf(panes, focus);

	// The pane the scroll stands nearest, live while a swipe moves; the
	// focused one once it settles or the focus moves.
	const [index, setIndex] = useState(focused);
	useLayoutEffect(() => setIndex(focused), [focused]);
	const settle = (at: number) => {
		const plane = planes[at];
		if (plane) focusPane(desk, item.id, plane);
	};

	const shown = Math.min(index, panes.length - 1);
	// The pane whose cells are edited holds the pager.
	const locked = useEditing() === focus;
	// The plane menu of the pane on screen: the sheet holds the pager still while open.
	const [menu, setMenu] = useState(false);
	const plane = planes[shown] ?? "";
	const count = paneCount(shown, panes.length);

	return (
		<section className={mobileDesk} aria-label={route.name} data-desk-screen="">
			{locked ? (
				<EditHeader />
			) : (
				<DeskHeader name={route.name} plane={plane} count={count} onMenu={() => setMenu(true)} />
			)}
			<Pager
				index={focused}
				onIndexChange={settle}
				onIndexPreview={setIndex}
				locked={locked}
				label={route.name}
				data-desk-pager=""
			>
				{panes.map((pane) => (
					// The plane screen is the pane as it is: it holds its own scroller.
					<MobileSlot
						key={pane.plane}
						shell={shell}
						planeId={pane.plane}
						at={{ kind: item.kind, desk, item: item.id }}
						active={pane.plane === focus}
						titled={false}
					/>
				))}
			</Pager>
			{plane ? (
				<PlaneMenu
					shell={shell}
					planeId={plane}
					place={item.kind === "strip" ? "strip" : "item"}
					open={menu}
					onOpenChange={setMenu}
				/>
			) : null}
		</section>
	);
}

/**
 * The header: the desk's name, then under it the title of the pane on
 * screen and the pager's n/m, and the ⋯ of the pane on screen.
 */
function DeskHeader({
	name,
	plane,
	count,
	onMenu,
}: {
	name: string;
	plane: string;
	count: string | null;
	onMenu: () => void;
}) {
	const node = useSpaceNode(plane || null);
	const looks = usePlaneLooks(useMemo(() => (plane ? [plane] : []), [plane]));
	const title = node?.title || looks[plane]?.title || "";
	const where = [title, count].filter(Boolean).join(" · ");
	return (
		<AppBar
			start={<AppBarBack />}
			title={name}
			subtitle={where ? <span data-desk-title="">{where}</span> : null}
			actions={node ? <MenuButton onClick={onMenu} /> : null}
		/>
	);
}
