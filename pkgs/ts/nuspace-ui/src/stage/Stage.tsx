// The stage: the working area where planes are drawn, the ViewerRef node's
// component (the wire type keeps that name). It draws the one thing the
// router shows (../core/router.ts), through its orchestrators:
//
//   solo     a plane outside any desk: one pane fills the stage
//            (../solo/Solo.tsx)
//   item     a desk item (../desk/Desk.tsx). A plane item: its plane alone,
//            full size, like solo. A strip: one row of columns left to
//            right, each the stage's full height with its panes stacked in
//            it. The row scrolls sideways only, in the kit's scroll area
//   desk     an empty desk: a hint to drag a plane in (../desk/Desk.tsx)
//   pending  a spinner, until the desks, the roles or a path url's answer land
//   missing  not found: a desk, a desk's item or a url that is none of
//            them, drawn as a pane (../pane/NotFound.tsx)
//
// Solo and desk are exclusive; the third orchestrator, the tray
// (../tray/TrayLayer.tsx), overlays either and is mounted by the shell over
// the whole window, outside the route.
//
// A pane draws the plane it shows: its recent, else its original. A link
// inside a desk item navigates that plane item or pane in place, through the
// router's anchor rule on the shell, which finds the pane by `data-pane`.
//
// Focus and scroll are this tab's, in memory, never in the desk. In a strip,
// focus moves on a click in a pane. A focus change, or a change of its place,
// brings the focused pane on screen, sideways only as far as needed. A pane
// row in the sidebar opening the strip (`openPane`) reveals its pane the same
// way, smoothly.
//
// The stage takes drops (./drop.tsx) anywhere on a pane: its left or right
// quarter, else its top or bottom half. Onto a plane item the two become a
// strip, side by side or stacked; inside a strip a pane there; anywhere on an
// empty desk; and onto a solo plane, which makes a new desk of the two
// (`dropOnSolo`). The stage's middle opens the plane full, as the plane
// menu's "Open in full". Where it lands is drawn as the region the drop
// makes (./DropRegion.tsx).
//
// The stage reports every shown plane to the server through
// `useShownPlanes` (../core/shown.ts): the router's, then the open tray
// panes, with their params, whenever either changes and once on load. A
// focus move changes neither, so it sends nothing. It also asks the server
// which plane a path url names, and keeps the bar on the solo plane's path
// (`usePathUrls`, ../core/paths.ts).
//
// One pane component for every orchestrator, and it never asks what kind of
// thing it is drawing: each pane reads its own node
// (`<stage>/panes/<pane>`, ../pane/state.ts) and hands the plane to its
// viewer (../viewer/). Nothing here reads what a pane shows: the
// orchestrators only say where each pane sits. A pane is keyed by its id,
// so one that stays in its column is never remounted.

import { EmptyState, type NodeProps, Spinner } from "@nustackdev/ui-kit";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { usePathUrls } from "../core/paths";
import {
	onReveal,
	paramsOf,
	type Route,
	useFocusedRoute,
	useRoute,
	useRoutes,
} from "../core/router";
import { useShownPlanes } from "../core/shown";
import { useCellSpecs } from "../core/stage";
import { shellMissing, stageArea, stageOne } from "../design";
import { Desk } from "../desk/Desk";
import type { PaneAt, StageView } from "../desk/drag";
import { locate } from "../desk/model";
import { paneIdOf } from "../pane/id";
import { NotFound } from "../pane/NotFound";
import { Pane } from "../pane/Pane";
import { Solo } from "../solo/Solo";
import { useStageDrop } from "./drop";

/** What the stage shows as a drop target, null for what takes no drop. */
export function stageViewOf(route: Route): StageView | null {
	if (route.kind === "solo") return { kind: "solo", plane: route.plane };
	if (route.kind === "desk") return { kind: "desk", desk: route.desk };
	if (route.kind !== "item") return null;
	return { kind: route.item.kind, desk: route.desk, item: route.item.id };
}

/** Where the panes the stage shows sit. */
function paneAt(route: Route): PaneAt {
	return route.kind === "item"
		? { kind: route.item.kind, desk: route.desk, item: route.item.id }
		: { kind: "solo" };
}

export function Stage({ path }: NodeProps) {
	const cellSpecs = useCellSpecs(path);
	const route = useRoute();
	const routes = useRoutes();
	const focused = useFocusedRoute();
	// The panes in order with their params, as a key.
	const panesKey = JSON.stringify(routes.map((id) => [id, paramsOf(id)]));
	const areaRef = useRef<HTMLDivElement | null>(null);
	const drop = useStageDrop(stageViewOf(route));

	useShownPlanes(path);
	usePathUrls(path);

	// The focused pane on screen. On every focus change, when the panes change
	// under it, and when its place changes (a move, a drop).
	const strip = route.kind === "item" && route.item.kind === "strip" ? route.item : null;
	const place = strip ? JSON.stringify(locate(strip, focused)) : "";
	// biome-ignore lint/correctness/useExhaustiveDependencies: runs on focus, the pane set and the focused pane's place, nothing else.
	useEffect(() => {
		if (strip && focused) show(areaRef.current, paneIdOf(focused), false);
	}, [focused, panesKey, place]);

	// A reveal (`openPane` from a sidebar pane row) may switch items first:
	// it scrolls once that strip is drawn, after the render it caused.
	const [reveal, setReveal] = useState<{ id: string } | null>(null);
	useEffect(() => onReveal((id) => setReveal({ id })), []);
	useEffect(() => {
		if (reveal) show(areaRef.current, paneIdOf(reveal.id), true);
	}, [reveal]);

	const at = paneAt(route);
	const pane = (plane: string): ReactNode => (
		<Pane
			stagePath={path}
			at={at}
			paneId={paneIdOf(plane)}
			planeId={plane}
			cellSpecs={cellSpecs}
			focused={plane === focused}
		/>
	);

	if (route.kind === "pending") {
		return (
			<div className={stageArea}>
				<EmptyState className={shellMissing} icon={<Spinner size="lg" tone="neutral" />} />
			</div>
		);
	}
	if (route.kind === "missing") {
		return (
			<div className={stageArea}>
				<div className={stageOne}>
					<NotFound what={route.what} />
				</div>
			</div>
		);
	}
	if (route.kind === "solo") return <Solo plane={route.plane} pane={pane} drop={drop} />;
	return <Desk route={route} pane={pane} drop={drop} areaRef={areaRef} />;
}

/** Scroll the pane `id` into view, only as far as needed. */
function show(area: HTMLElement | null, id: string, animate: boolean): void {
	const smooth = animate && !window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
	const panes = area ? [...area.querySelectorAll<HTMLElement>("[data-pane]")] : [];
	panes
		.find((el) => el.dataset.pane === id)
		?.scrollIntoView?.({
			block: "nearest",
			inline: "nearest",
			behavior: smooth ? "smooth" : "auto",
		});
}
