// Where a Cell shows, every way to open one, and what a click on a link does.
//
// A window shows a Cell once. What puts it somewhere takes it from where it was,
// with the params it shows with there:
//
//   in full        by itself on the stage. From a desk, the desk keeps it, and
//                  Back returns there
//   beside         next to the pane that has the focus (../desk/open.ts)
//   in a new desk  a new desk with it alone. The desk it is on keeps it too
//   in the tray    a window of its own. It leaves the desk, and a stage that
//                  shows it by itself goes home. Not home itself, as there is
//                  nothing else to go to
//   in a window    a drop on a window of the tray, which shows it in place of
//     of the tray  what it had
//
// What the stage comes to show leaves the tray by itself (../tray/store.ts).
//
// A link inside a Viewer goes to its Cell where that shows already, else the
// Viewer shows it in its place: a pane of a desk keeps the link it had
// (./router.ts `navigate`), and a window of the tray stays where it is. A link
// outside of any, as a row of the sidebar is, opens in full.

import {
	type AnchorRule,
	defaultAnchorRule,
	History,
	nodeAt,
	parseQuery,
} from "@nustackdev/ui-kit";
import * as M from "../desk/model";
import { closeTrayWindow, inTray, openTrayWindow, retargetTray, trayLink } from "../tray/store";
import { cellAround, revealViewer } from "../viewer/reveal";
import { changeDesk, knownDesks, writeDesks } from "./desks";
import {
	currentDesk,
	currentRoute,
	linksOf,
	navigate,
	openDesk,
	openItem,
	openPane,
	openSolo,
	resolve,
	shapeOf,
	whenFound,
} from "./router";
import {
	type Branch,
	CELLS,
	cellProp,
	emitViewers,
	type Item,
	inProp,
	type Link,
	type Look,
	type Params,
	ROOT,
} from "./wire";

/** On a link to a strip: the Cell of the pane that gets the focus there. */
export const PANE_ATTR = "data-opens-pane";

/** Where a Cell shows. */
export type Where =
	| { kind: "none" }
	/** By itself on the stage. */
	| { kind: "full"; params: Params }
	/** On the desk that shows, maybe on another item of it. */
	| { kind: "desk"; desk: string; item: Item; params: Params }
	/** In the tray, its window open or not. */
	| { kind: "tray"; params: Params };

export function whereIs(cell: string): Where {
	const route = currentRoute();
	const shown = linksOf(route).find((link) => link.cell === cell);
	if (shown && route.kind === "solo") return { kind: "full", params: shown.params };
	if (shown && route.kind === "item")
		return { kind: "desk", desk: route.desk, item: route.item, params: shown.params };
	if (inTray(cell)) return { kind: "tray", params: trayLink(cell).params };
	const desk = currentDesk();
	for (const item of knownDesks()?.[desk]?.items ?? []) {
		const link = M.shownLinks(item).find((one) => one.cell === cell);
		if (link) return { kind: "desk", desk, item, params: link.params };
	}
	return { kind: "none" };
}

/** `link` with the params it shows with where it is, when it brings none. */
export function withParams(link: Link, where: Where = whereIs(link.cell)): Link {
	const bare = Object.keys(link.params).length === 0;
	return bare && where.kind !== "none" ? { cell: link.cell, params: where.params } : link;
}

/** Go to a Cell where it shows. */
function goTo(cell: string, where: Where): void {
	if (where.kind === "desk") {
		if (where.item.kind === "strip") openPane(where.desk, where.item.id, cell);
		else openItem(where.desk, where.item.id);
	} else if (where.kind === "tray") openTrayWindow(trayLink(cell));
	revealViewer(cell, true);
}

/** Take a Cell away from where it shows. */
function takeAway(cell: string, where: Where): void {
	if (where.kind === "full") History.push("/");
	else if (where.kind === "tray") closeTrayWindow(cell);
	else if (where.kind === "desk") {
		const { id, kind } = where.item;
		changeDesk(where.desk, (d) =>
			kind === "strip" ? M.closePane(d, id, cell) : M.closeItem(d, id),
		);
	}
}

/** Whether `cell` shows, and then it is gone to. */
function goToShown(cell: string): boolean {
	const where = whereIs(cell);
	if (where.kind !== "none") goTo(cell, where);
	return where.kind !== "none";
}

/** One that shows by itself already loses the params that `link` doesn't bring. */
export function openInFull(link: Link): void {
	const where = whereIs(link.cell);
	openSolo(where.kind === "full" ? link : withParams(link, where));
}

/** Write a new desk with these items, and go there. Its id, "" when the desks are not known yet. */
export function openNewDesk(items: Item[] = []): string {
	if (!knownDesks()) return "";
	const id = M.mintDeskId((one) => !!knownDesks()?.[one]);
	writeDesks({ [id]: { name: M.NEW_DESK_NAME, items } });
	openDesk(id);
	return id;
}

export function openInNewDesk(link: Link): void {
	const id = M.mintItemId({ name: "", items: [] });
	openNewDesk([{ id, kind: "cell", original: withParams(link) }]);
}

/**
 * The Page that "/" leads to: the first one at the top, as far as the sidebar
 * knows them. The server decides it, by the same rule (`_find`, web/opening.py).
 */
function homePage(): string {
	const props = nodeAt(CELLS)?.props ?? {};
	const top = (props[inProp(ROOT)] as Branch | undefined)?.cells ?? [];
	return top.find((id) => (props[cellProp(id)] as Look | undefined)?.kind === "page") ?? "";
}

/** Whether `cell` can't go to the tray: it is home, by itself on the stage. */
export function staysOnStage(cell: string): boolean {
	return whereIs(cell).kind === "full" && cell === homePage();
}

export function openInTray(link: Link): void {
	const { cell } = link;
	const where = whereIs(cell);
	if (where.kind === "tray") goTo(cell, where);
	else if (!staysOnStage(cell)) {
		takeAway(cell, where);
		openTrayWindow(withParams(link, where));
	}
}

/** Show `link` in the window of `tray`, in place of what that shows. */
export function replaceInTray(tray: string, link: Link): void {
	const { cell } = link;
	const where = whereIs(cell);
	if (cell === tray || staysOnStage(cell)) return;
	takeAway(cell, where);
	retargetTray(tray, withParams(link, where));
	revealViewer(cell, true);
}

/** Follow `link` out of the Viewer of `from`, "" when it is in none. */
export function follow(link: Link, from: string): void {
	if (!from) openInFull(link);
	else if (link.cell !== from && goToShown(link.cell)) return;
	else if (whereIs(from).kind === "tray") retargetTray(from, link);
	else navigate(link, from);
}

/** The rule for a click on a link in the app. */
export const openRule: AnchorRule = (href, gesture, anchor, event) => {
	const { pathname, search, hash } = new URL(href, window.location.origin);
	if (gesture !== "plain" || hash) return defaultAnchorRule(href, gesture, anchor, event);
	const params = parseQuery(search);
	const shape = shapeOf(pathname);
	const to = resolve({ path: pathname, query: params });
	const from = cellAround(anchor);
	if (to.kind === "solo") follow({ cell: to.cell, params: to.params }, from);
	else if (to.kind === "item") {
		const pane = anchor.getAttribute(PANE_ATTR);
		if (pane) openPane(to.desk, to.item.id, pane);
		else openItem(to.desk, to.item.id);
	} else if (
		to.kind === "pending" &&
		shape.kind === "path" &&
		["desk", "tray"].includes(whereIs(from).kind)
	) {
		// Which Cell it is decides whether the pane or the window shows it.
		whenFound(shape.address, (cell) => {
			if (cell) follow({ cell, params }, from);
			else defaultAnchorRule(href, gesture, anchor, event);
		});
		emitViewers("address.find", { address: shape.address });
	} else return defaultAnchorRule(href, gesture, anchor, event);
	return true;
};
