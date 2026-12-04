// The desk screen: one desk item, its panes, swiped through one at a time, in
// reading order (column by column, top to bottom). The layout stays as saved:
// the phone only reads it. Switching item goes through the sidebar.
//
// On top the kit AppBar every screen wears: the desk's name as
// the title, and under it the pane on screen and where the pager stands,
// "Jobs · 2/5", the counter following a swipe as it moves. A plane item is
// one pane: its title alone. On the right the ⋯, the facts and actions of
// the pane on screen (../plane/PlaneInfoSheet.tsx). Panes turn by swipe
// only: no buttons.
//
// The pager is the kit Pager, each pane a plane screen
// (../plane/MobilePlane.tsx) scrolling up and down inside itself: the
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
import { AppBar, AppBarBack, Pager } from "@nustackdev/ui-kit";
import { useEffect, useLayoutEffect, useMemo, useState } from "react";
import { usePlaneLooks } from "../../core/looks";
import { focusPane, type Route } from "../../core/router";
import { mobileDesk } from "../../design";
import { paneIdOf } from "../../pane/id";
import { panePath, usePaneHead } from "../../pane/state";
import type { CellSpec } from "../../plane/types";
import { useEditing } from "../plane/editing";
import { EditHeader, InfoButton, MobilePlane } from "../plane/MobilePlane";
import { PlaneInfoSheet } from "../plane/PlaneInfoSheet";
import { paneCount, paneIndexOf, panesOf } from "./model";

export function MobileDesk({
	stagePath,
	route,
	cellSpecs,
}: {
	stagePath: Path;
	route: Extract<Route, { kind: "item" }>;
	cellSpecs: CellSpec[];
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
	// The pane whose facts are open, held through the sheet's close.
	const [info, setInfo] = useState<string | null>(null);
	const [infoPlane, setInfoPlane] = useState("");
	useEffect(() => {
		if (info) setInfoPlane(info);
	}, [info]);
	const count = paneCount(shown, panes.length);

	return (
		<section className={mobileDesk} aria-label={route.name} data-desk-screen="">
			{locked ? (
				<EditHeader />
			) : (
				<DeskHeader
					stagePath={stagePath}
					name={route.name}
					plane={planes[shown] ?? ""}
					count={count}
					onInfo={() => setInfo(planes[shown] ?? null)}
				/>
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
					<MobilePlane
						key={pane.plane}
						stagePath={stagePath}
						planeId={pane.plane}
						cellSpecs={cellSpecs}
						active={pane.plane === focus}
						titled={false}
					/>
				))}
			</Pager>
			{infoPlane ? (
				<PlaneInfoSheet
					stagePath={stagePath}
					planeId={infoPlane}
					open={info !== null}
					onClose={() => setInfo(null)}
				/>
			) : null}
		</section>
	);
}

const NO_PATH: string[] = [];

/**
 * The header: the desk's name, then under it the title of the pane on
 * screen and the pager's n/m, and the ⋯ of the pane on screen.
 */
function DeskHeader({
	stagePath,
	name,
	plane,
	count,
	onInfo,
}: {
	stagePath: Path;
	name: string;
	plane: string;
	count: string | null;
	onInfo: () => void;
}) {
	const head = usePaneHead(plane ? panePath(stagePath, paneIdOf(plane)) : NO_PATH);
	const looks = usePlaneLooks(useMemo(() => (plane ? [plane] : []), [plane]));
	const title = head?.title || looks[plane]?.title || "";
	const where = [title, count].filter(Boolean).join(" · ");
	return (
		<AppBar
			start={<AppBarBack />}
			title={name}
			subtitle={where ? <span data-desk-title="">{where}</span> : null}
			actions={head ? <InfoButton onClick={onInfo} /> : null}
		/>
	);
}
