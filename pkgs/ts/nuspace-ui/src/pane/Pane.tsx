// One pane: one slot on the stage showing one plane. Its header on top
// (the trail down to the plane's icon and name, the actions), the plane
// under it in its body, a native scroller.
// What draws the plane is the pane's viewer (../viewer/Viewer.tsx): the pane
// is the slot, the viewer fills it.
//
// It reads its own PaneRef node (./state.ts) and nothing else: head, cells,
// trail and why it is absent all ride that node, and every op it sends
// rides that node's path (rename, icon, delete, flags, restart and the
// plane's cell ops). Its `...` offers delete off its own head's `system`.
// A delete sends the op and nothing more: when the plane goes, every pane on
// it (or under it) turns absent `missing`, and a pane that had a plane and
// turns missing leaves (`leavePlanes`: a solo plane goes home, a desk item is
// pruned by the server).
//
// Where it sits (`at`) is solo, a plane item, a pane in a strip, or the
// tray. In a strip a click focuses it (per tab, never stored), and the
// focused pane's name is the bright one (`data-focused` on the pane), the
// others dimmed. Solo, a plane item and a tray pane are always focused:
// there is nothing else to focus.
//
// `data-pane` is the pane's own id (./id.ts): the shell's link rule finds the
// pane a link was clicked in by it, and navigates that pane in place, a tray
// pane's tray included (../core/open.ts `follow`). An open that finds the
// pane on screen flashes it by it too (./flash.ts).
//
// Close takes the pane out of its strip, the plane item out of its desk, or
// the plane out of the tray. A solo plane has nothing to close.
//
// In the tray (../tray/TrayLayer.tsx) the pane is always focused, and a
// plane that goes leaves the tray quietly instead: no toast, no navigation,
// the stage is not the tray's business. It has no header of its own: the
// tray's header is, and it draws the same plane menu, handed out through
// `header`. Its Add plane inside opens the new plane in the tray, as a link
// there does.
//
// Solo and as a plane item, the pane is the stage's scroller: while the
// tray's side panel is open over the stage, the plane in its body moves only
// as far as the panel needs (`--tray-inset`, set by ../shell/Shell.tsx; see
// ../design/document.ts `docPlaneWidth`). Every pane body pads its bottom by
// the tray's bottom panes (`--tray-bottom`), so its last cells scroll clear.
//
// The plane's menu (../menu/PlaneMenuItems.tsx) is built here, once, for
// wherever the pane sits (./place.ts): the header's `...`, its right-click
// and a click on its own name or icon all open it. Its Rename... and
// Change icon... open the plane dialog (../menu/PlaneDialog.tsx), which
// writes through `notify`, optimistic on the pane's node; the next
// `set_head` confirms them. Its view flags are the plane's (`plane.web`),
// switched at once on the pane's node. Which of these a plane takes is its
// viewer's (../menu/PlaneMenuItems.tsx `VIEWER_ROWS`): an inspector pane has
// no name or icon to edit, no restart and no view group.
//
// A pane whose Plane is absent (none by that id, or a removed one) says so
// in place of the viewer, with a way to close it where there is one, and
// offers no name or icon to edit. Its header carries the plane id.
//
// A pane whose head or cells have not landed yet draws the viewer skeleton,
// the same one the boot draws, so a switch and a first load look alike.
//
// The body holds the plane's layout areas (../plane/Plane.tsx); while a
// cell is dragged, the drop zones of the areas it has no rows in sit over
// the body's edges (../plane/layout/Zones.tsx). How wide the body is says
// whether the plane's rails start folded (../plane/layout/rails.ts).
//
// The body's scroll is the node's too: `set_follow` keeps it at its end as
// it grows, `scroll` moves it once (./scroll.ts). The server or a cell on the
// pane sends them.

import type { Path } from "@nustackdev/ui-core";
import { Button, pathKey, ScrollArea } from "@nustackdev/ui-kit";
import { type ReactNode, useCallback, useEffect, useMemo, useRef } from "react";
import { usePaneNames } from "../core/paths";
import { focusPane, leavePlanes } from "../core/router";
import { notifyOp } from "../core/wire";
import {
	paneBody,
	paneBodyFrame,
	paneBodyInset,
	paneBodyScroll,
	paneBodyViewport,
	shellPane,
} from "../design";
import type { PaneAt } from "../desk/drag";
import type { PlaneEdit } from "../menu/dialog";
import type { PlaneMenuProps } from "../menu/PlaneMenuItems";
import type { PlaneHandle } from "../plane/api";
import { NarrowPane, useNarrow } from "../plane/layout/rails";
import { Zones } from "../plane/layout/Zones";
import type { Notify, Ops } from "../plane/ops";
import type { AbsentReason, ActivePlane, CellSpec, Layout, PaneHead } from "../plane/types";
import { deletedPlane } from "../refs/toast";
import { openAddPlane } from "../sidebar/add";
import { closeTrayPane } from "../tray/store";
import { Viewer } from "../viewer/Viewer";
import type { PaneId } from "./id";
import { GoHome, NotFoundBody } from "./NotFound";
import { PaneHeader } from "./PaneHeader";
import { closeOf, paneParams, placeOf } from "./place";
import { useScroller } from "./scroll";
import {
	markScrolled,
	panePath,
	patchPaneMeta,
	patchPaneTitle,
	usePaneAbsent,
	usePaneCells,
	usePaneFollow,
	usePaneHead,
	usePaneLayout,
	usePaneScroll,
	usePaneScrolled,
	usePaneTrail,
} from "./state";
import { ABSENT_TEXT, TITLE_FALLBACK } from "./titles";
import { ViewerSkeleton } from "./ViewerSkeleton";

export { ABSENT_TEXT, TITLE_FALLBACK };

/** A pane's title: the plane's, the id for an absent one, else the fallback. */
export function paneTitle(
	planeId: string,
	head: { title: string } | null,
	absent: AbsentReason | null,
): string {
	return absent ? planeId : head?.title || TITLE_FALLBACK;
}

/**
 * Delete the pane's plane and everything under it, and toast an Undo. No
 * confirm: the Undo is the way back. The panes on what went leave as they
 * turn missing.
 */
export function deleteFromPane(notify: Notify, planeId: string, title: string): void {
	notify("plane.delete", {});
	deletedPlane(planeId, title);
}

const SOLO: PaneAt = { kind: "solo" };

export function Pane({
	stagePath,
	at = SOLO,
	paneId,
	planeId,
	cellSpecs,
	focused,
	header,
}: {
	/** The stage (the ViewerRef node): the panes and every cell's ui hang under it. */
	stagePath: Path;
	/** Where the pane sits: what its header drags as, what a click and close do. */
	at?: PaneAt;
	/** The pane's own id (./id.ts): its node, its `data-pane`. */
	paneId: PaneId;
	/** The plane it shows. */
	planeId: string;
	cellSpecs: CellSpec[];
	focused: boolean;
	/** Drawn in place of the pane's header, with the plane's menu: a tray pane's. */
	header?: (menu: PlaneMenuProps) => ReactNode;
}) {
	const stageKey = pathKey(stagePath);
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const path = useMemo(() => panePath(stagePath, paneId), [stageKey, paneId]);
	const head = usePaneHead(path);
	const cells = usePaneCells(path);
	const layout = usePaneLayout(path);
	const trail = usePaneTrail(path);
	const absent = usePaneAbsent(path);
	const plane = usePlane(planeId, head, cells, layout);

	// The body's scroll, as the node says.
	const viewport = useRef<HTMLDivElement | null>(null);
	const content = useRef<HTMLDivElement | null>(null);
	const narrow = useNarrow(viewport);
	const onScrolled = useCallback((seq: string) => markScrolled(path, seq), [path]);
	useScroller({
		viewport,
		content,
		follow: usePaneFollow(path),
		scroll: usePaneScroll(path),
		applied: usePaneScrolled(path),
		ready: plane != null,
		onApplied: onScrolled,
	});

	// One ref per op, on this pane's own node: the path says the plane.
	const notify = useCallback<Notify>(
		(op, args) => notifyOp<Ops, typeof op>(path, op, args),
		[path],
	);

	// Optimistic: the switch moves now, the next `set_head` confirms it.
	const onMeta = (flags: Record<string, boolean | string>) => {
		patchPaneMeta(path, flags);
		notify("plane.web", { flags });
	};
	// A pane that had its plane and turns missing leaves: the plane went. A
	// tray drops it, had or not: one restored on load may name a plane gone
	// since.
	const inTray = at.kind === "tray";
	const had = useRef(false);
	useEffect(() => {
		if (head) had.current = true;
	}, [head]);
	useEffect(() => {
		if (!absent) return;
		if (inTray) closeTrayPane(paneId);
		else if (had.current) leavePlanes([planeId], true);
	}, [absent, planeId, paneId, inTray]);

	// Capture, so a click that a cell handles and stops still moves focus.
	// Only a strip has focus to move; a tray is always focused.
	const [deskId, itemId] = at.kind === "strip" ? [at.desk, at.item] : ["", ""];
	const claim = useCallback(() => {
		if (deskId) focusPane(deskId, itemId, planeId);
	}, [deskId, itemId, planeId]);
	const close = closeOf(at, planeId, paneId);
	const title = paneTitle(planeId, head, absent);
	const onDelete =
		head && !head.system ? () => deleteFromPane(notify, planeId, head.title || planeId) : undefined;
	// The viewer fills this in: a press anywhere in the pane can start a box
	// selection over its cells.
	const viewerHandle = useRef<PlaneHandle | null>(null);
	// The stage's scroller: solo or a plane item, clear of the tray's side panel.
	const inset = at.kind === "solo" || at.kind === "plane";

	// The plane's name and icon, edited in the plane dialog.
	// No name given, the server names a plane by its id.
	const untitled = head != null && (head.title === "" || head.title === planeId);
	const edit: PlaneEdit | undefined = head
		? {
				name: untitled ? "" : head.title,
				icon: typeof head.meta.icon === "string" ? head.meta.icon : "",
				rename: (next) => {
					patchPaneTitle(path, next);
					notify("plane.rename", { title: next });
				},
				setIcon: (icon) => {
					patchPaneMeta(path, { icon });
					notify("plane.icon", { icon });
				},
			}
		: undefined;
	const landed = head != null && !absent;
	const names = usePaneNames(landed ? path : null);
	const menu: PlaneMenuProps = {
		planeId,
		place: placeOf(at),
		title: head?.title ?? "",
		icon: head?.meta.icon,
		names,
		params: () => paneParams(at, planeId, paneId),
		info: { path, ask: () => notify("plane.info", {}) },
		viewer: head?.viewer,
		landed,
		close,
		add: () => openAddPlane({ parent: planeId, pane: planeId, tray: inTray }),
		edit,
		restart: () => notify("plane.restart", {}),
		view: head ? { values: head.meta, onChange: onMeta } : undefined,
		remove: onDelete,
	};
	return (
		<section
			className={shellPane}
			aria-label={title}
			data-pane={paneId}
			data-focused={focused ? "" : undefined}
			onPointerDownCapture={claim}
		>
			{header ? (
				header(menu)
			) : (
				<PaneHeader
					at={at}
					planeId={planeId}
					title={title}
					icon={head?.meta.icon}
					trail={absent ? [] : trail.map((c) => ({ ...c, title: c.title || TITLE_FALLBACK }))}
					focused={focused}
					onClose={close}
					menu={menu}
				/>
			)}
			<div className={paneBodyFrame}>
				<NarrowPane.Provider value={narrow}>
					<ScrollArea
						className={paneBodyScroll}
						viewportClassName={paneBodyViewport}
						viewportRef={viewport}
					>
						{/* A press off the cells starts a box selection over them. */}
						<div
							ref={content}
							className={inset ? paneBodyInset : paneBody}
							onPointerDown={(e) => viewerHandle.current?.press(e)}
						>
							{absent ? (
								<NotFoundBody
									text={ABSENT_TEXT[absent]}
									action={
										close ? (
											<Button variant="ghost" size="sm" onClick={close}>
												Close
											</Button>
										) : (
											<GoHome />
										)
									}
								/>
							) : plane == null ? (
								<ViewerSkeleton />
							) : (
								<Viewer
									stagePath={stagePath}
									panePath={path}
									plane={plane}
									cellSpecs={cellSpecs}
									notify={notify}
									handleRef={viewerHandle}
									focused={focused}
								/>
							)}
						</div>
					</ScrollArea>
				</NarrowPane.Provider>
				{plane && !absent && (plane.viewer ?? "web") === "web" ? (
					<Zones
						plane={planeId}
						layout={plane.layout ?? null}
						takes={plane.meta.editable && !plane.system}
						narrow={narrow}
					/>
				) : null}
			</div>
		</section>
	);
}

const NO_PLANE = null;

/** The pane's plane as its body draws it: head, cells and their layout, once both landed. */
function usePlane(
	planeId: string,
	head: PaneHead | null,
	cells: ActivePlane["cells"] | null,
	layout: Layout | null,
) {
	return useMemo<ActivePlane | null>(
		() =>
			head && cells
				? {
						plane_id: planeId,
						title: head.title,
						meta: head.meta,
						system: head.system,
						viewer: head.viewer,
						cells,
						layout: layout ?? undefined,
					}
				: NO_PLANE,
		[planeId, head, cells, layout],
	);
}
