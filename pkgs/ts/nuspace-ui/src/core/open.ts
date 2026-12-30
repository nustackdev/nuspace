// Where a Cell shows, and what a click on a link does.
//
// A window shows a Cell once. What puts it somewhere takes it from where it was:
//
//   in full       by itself on the stage. From a desk, the desk keeps it, and
//                 Back returns there
//   beside        next to the pane that has the focus (../desk/open.ts)
//   in a new desk  a new desk with it alone. The desk it is on keeps it too
//
// A link inside a Viewer goes to its Cell where that shows already, else the
// Viewer shows it in its place: a pane of a desk keeps the link it had
// (./router.ts `navigate`). A link outside of any, as a row of the sidebar is,
// opens in full. From a desk the params go along: those it shows with there.

import { type AnchorRule, defaultAnchorRule, parseQuery } from "@nustackdev/ui-kit";
import * as M from "../desk/model";
import { cellAround, revealViewer } from "../viewer/reveal";
import { knownDesks, writeDesks } from "./desks";
import {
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
import { emitViewers, type Item, type Link, type Params } from "./wire";

/** On a link to a strip: the Cell of the pane that gets the focus there. */
export const PANE_ATTR = "data-opens-pane";

/** Where a Cell shows. */
export type Where =
	| { kind: "none" }
	/** By itself on the stage. */
	| { kind: "full"; params: Params }
	/** On the desk that shows, maybe on another item of it. */
	| { kind: "desk"; desk: string; item: Item; params: Params };

export function whereIs(cell: string): Where {
	const route = currentRoute();
	const shown = linksOf(route).find((link) => link.cell === cell);
	if (route.kind === "solo" && shown) return { kind: "full", params: shown.params };
	if (route.kind !== "item") return { kind: "none" };
	const { desk } = route;
	// What the stage shows comes first.
	for (const item of [route.item, ...(knownDesks()?.[desk]?.items ?? [])]) {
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
	}
	revealViewer(cell, true);
}

/** Whether `cell` shows, and then it is gone to. */
export function goToShown(cell: string): boolean {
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

/** Follow `link` out of the Viewer of `from`, "" when it is in none. */
function follow(link: Link, from: string): void {
	if (!from) openInFull(link);
	else if (link.cell === from || !goToShown(link.cell)) navigate(link, from);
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
		currentRoute().kind === "item" &&
		from
	) {
		// Which Cell it is decides whether the pane stays on its desk.
		emitViewers("address.find", { address: shape.address });
		whenFound(shape.address, (cell) => {
			if (cell) follow({ cell, params }, from);
			else defaultAnchorRule(href, gesture, anchor, event);
		});
	} else return defaultAnchorRule(href, gesture, anchor, event);
	return true;
};
