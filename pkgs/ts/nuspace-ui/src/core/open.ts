// Where a plane is on screen, and every way to open one: the plane menu's
// destination rows (../menu/PlaneMenuItems.tsx), a link's click and the
// sidebar's rows.
//
// A plane can be full (solo, outside any desk), in the current desk (a plane
// item, or a pane of a strip) or in the tray. On screen is full or the
// current desk, plus the tray; a desk the tab is not on is only saved, so a
// plane may sit in many of those. A plane is on screen at most once: what
// puts it somewhere on screen takes it out of wherever else it is.
//
//   Open              a sidebar row's: full, as its click
//   Open in full      full; from a desk the desk keeps its pane (Back
//                     returns to it), from the tray its window closes
//   Open to the side  beside the focused pane of the current desk; on a
//                     full plane a new desk of the two; from the tray its
//                     window closes first
//   Open in tray      its window; from the stage the pane leaves
//                     the desk, or a full plane goes home. Not for home's
//                     own plane shown full: it has nowhere to go
//   Open in a new desk  a new desk of it, gone to; from the stage a copy (the
//                     desk it is in stays saved), from the tray its window
//                     closes
//   Replace           a drop on a tray window (`replaceInTray`), no menu
//                     row: the window shows it in place, as a link followed
//                     there does; it leaves the stage or its own window, and
//                     the plane it replaces leaves the tray
//
// A menu leaves out the row of the spot the plane is in already
// (../menu/openRows.ts), and Open but on a sidebar row. A sidebar row's
// click and its menu's Open go full, always. A focus brings the pane on screen (its desk item, scrolled to) or
// opens and raises its tray window, then flashes it (../pane/flash.ts).
// Params travel with every move: the ones it shows where it is.
//
// A link in content (`follow`) focuses its plane where it is on screen
// already; otherwise it navigates the pane it sits in: a desk pane in place,
// a tray pane its tray, full goes full. One outside any pane (a sidebar row)
// opens the plane full, its tray window closed. The
// tray leaves the stage alone for whatever the stage comes to show: the tray
// layer drops it (../tray/store.ts `useStageTrays`).
//
// Shared with the phone, so no drag and drop here: Open to the side is
// desktop's (../desk/open.ts), on top of this.

import type { AnchorRule } from "@nustackdev/ui-kit";
import * as M from "../desk/model";
import { flashPane } from "../pane/flash";
import { folderKey, setFolded } from "../sidebar/folders";
import { closeTrayPane, inTray, retargetTray, trayLink, trayPlane } from "../tray/store";
import {
	closeItem,
	closePane,
	currentRoute,
	knownDesks,
	type Link,
	navigate,
	openDesk,
	openHome,
	openItem,
	openPane,
	openPlane,
	type Params,
	paneOf,
	paneRule,
	planeLinkOf,
	writeDesks,
} from "./router";

/** Where a plane is on screen. */
export type Where =
	| { kind: "none" }
	/** Solo, outside any desk. */
	| { kind: "full"; params: Params }
	/** An item of the current desk: a plane item, or a strip with a pane showing it. */
	| { kind: "desk"; desk: string; item: M.Item; params: Params }
	| { kind: "tray"; params: Params };

const NONE: Where = { kind: "none" };

/** The link plane `plane` shows in the current desk's item `item`, if any. */
function shownIn(item: M.Item, plane: string): Link | undefined {
	return M.shownLinks(item).find((l) => l.plane === plane);
}

/**
 * Where `plane` is on screen: what the stage shows first, then the tray, then
 * the current desk's other items.
 */
export function whereIs(plane: string): Where {
	if (!plane) return NONE;
	const route = currentRoute();
	if (route.kind === "solo" && route.plane === plane) return { kind: "full", params: route.params };
	const shown = route.kind === "item" ? shownIn(route.item, plane) : undefined;
	if (route.kind === "item" && shown) {
		return { kind: "desk", desk: route.desk, item: route.item, params: shown.params };
	}
	if (inTray(plane)) return { kind: "tray", params: trayLink(plane).params };
	if (route.kind === "item" || route.kind === "desk") {
		for (const item of knownDesks()?.[route.desk]?.items ?? []) {
			const link = shownIn(item, plane);
			if (link) return { kind: "desk", desk: route.desk, item, params: link.params };
		}
	}
	return NONE;
}

/** The link `plane` is shown with where it is: {} when nowhere. */
export function linkAt(plane: string, where: Where): Link {
	return { plane, params: where.kind === "none" ? {} : { ...where.params } };
}

/** Focus `plane` where it is: its pane brought on screen, or its tray window raised. Then flash it. */
export function focusAt(plane: string, where: Where): void {
	if (where.kind === "none") return;
	if (where.kind === "desk") {
		if (where.item.kind === "strip") openPane(where.desk, where.item.id, plane);
		else openItem(where.desk, where.item.id);
	} else if (where.kind === "tray") trayPlane(trayLink(plane));
	flashPane(plane);
}

/** Take `plane` off the stage where it is: out of the current desk, or a full plane home. */
function offStage(plane: string, where: Where): void {
	if (where.kind === "full") openHome();
	else if (where.kind === "desk") {
		if (where.item.kind === "strip") closePane(where.desk, where.item.id, plane);
		else closeItem(where.desk, where.item.id);
	}
}

/** The home plane, "" while the roles are unknown. */
function homePlane(): string {
	return planeLinkOf("/")?.plane ?? "";
}

/**
 * Open `to` full: "Open in full", and a sidebar row's click (a plane url
 * followed outside any pane). From the tray its window closes first; a desk
 * holding it stays as it is, left. A bare link (`to` an id, or no params)
 * takes the params the plane shows where it is.
 */
export function openInFull(to: string | Link): void {
	const plane = typeof to === "string" ? to : to.plane;
	const where = whereIs(plane);
	const bare = typeof to === "string" || Object.keys(to.params).length === 0;
	if (where.kind === "tray") closeTrayPane(plane);
	openPlane(bare ? linkAt(plane, where) : to);
}

/** Whether "Open in tray" has nowhere to take `plane` from: home's own plane, shown full. */
export function trayless(plane: string): boolean {
	const route = currentRoute();
	return route.kind === "solo" && route.plane === plane && plane === homePlane();
}

/** "Open in tray": from the stage, taken off it first. Not offered for a plane in the tray already. */
export function openInTray(plane: string): void {
	const where = whereIs(plane);
	if (trayless(plane)) return;
	const link = linkAt(plane, where);
	offStage(plane, where);
	trayPlane(link);
}

/**
 * A plane dropped on the tray window `tray`: the window shows `link` in
 * place, its slot, size and place kept, as a link followed in it does
 * (`retargetTray`). The plane leaves wherever else it is on screen, the
 * stage or its own window, with the params it shows there; the plane the
 * window showed leaves the tray. Onto its own window: a flash. Home's own
 * plane shown full stays (`trayless`).
 */
export function replaceInTray(tray: string, link: Link): void {
	const { plane } = link;
	if (!plane || !inTray(tray) || trayless(plane)) return;
	if (plane === tray) {
		focusAt(plane, { kind: "tray", params: trayLink(plane).params });
		return;
	}
	const where = whereIs(plane);
	const to = where.kind === "none" ? link : linkAt(plane, where);
	if (where.kind === "tray") closeTrayPane(plane);
	else offStage(plane, where);
	retargetTray(tray, to);
	flashPane(plane);
}

/**
 * "Open in a new desk": a new desk named "Untitled" of `plane` as its one
 * item, with the params it shows, its folder open, gone to. From the tray its
 * window closes.
 */
export function openInNewDesk(plane: string): void {
	const where = whereIs(plane);
	const link = linkAt(plane, where);
	if (where.kind === "tray") closeTrayPane(plane);
	const desks = knownDesks();
	const id = M.mintDeskId((x) => !!desks?.[x]);
	const empty: M.Desk = { name: M.NEW_DESK_NAME, items: [] };
	const item: M.Item = { id: M.mintItemId(empty), kind: "plane", original: link };
	writeDesks({ [id]: M.addItem(empty, item, 0) });
	setFolded(folderKey(id), false);
	openDesk(id);
}

/**
 * Whether a link in the pane showing `from` focuses its plane where it is
 * on screen already (full, the current desk, a tray window) instead of
 * navigating: the one rule for every link in content. Its own plane (new
 * params) navigates in place.
 */
export function focusLink(link: Link, from: string): boolean {
	if (!from || link.plane === from) return false;
	const where = whereIs(link.plane);
	if (where.kind === "none") return false;
	focusAt(link.plane, where);
	return true;
}

/**
 * A link followed from the pane showing `from` ("" outside any), a tray's
 * when `tray`. A plane on screen already is focused there (`focusLink`).
 * Otherwise a tray pane points its tray at it, a stage pane navigates in
 * place (../core/router.ts `navigate`: a desk pane writes its recent and
 * keeps its original, full goes full). Outside any pane (a sidebar row, a
 * nav or rail row) it opens full, always (`openInFull`).
 */
export function follow(link: Link, from = "", tray = false): void {
	if (!link.plane) return;
	if (!from) openInFull(link);
	else if (focusLink(link, from)) return;
	else if (tray) retargetTray(from, link);
	else navigate(link, from);
}

/** The plane of the tray pane `el` sits in, "" outside any. */
export function trayPaneOf(el: Element | null | undefined): string {
	const pane = el?.closest?.("[data-pane]");
	return pane?.closest("[data-slot=tray]") ? (pane.getAttribute("data-pane") ?? "") : "";
}

/**
 * The anchor rule: a plane url (or "/", home's) follows `follow` from the
 * pane the anchor sits in. The rest (a desk or item url, a path url not
 * resolved yet) is the router's (./router.ts `paneRule`). The desktop
 * shell's and the phone's alike.
 */
export const openRule: AnchorRule = (href, gesture, anchor, event) => {
	const link = planeLinkOf(href);
	if (!link) return paneRule(href, gesture, anchor, event);
	const tray = trayPaneOf(anchor);
	follow(link, tray || paneOf(anchor), tray !== "");
	return true;
};
