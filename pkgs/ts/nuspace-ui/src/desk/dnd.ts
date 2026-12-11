// The drag payloads every drop site shares, and the one call a drop makes.
//
// Three kinds of drag, each under its own type on the `DataTransfer`:
//
//   PLANE_MIME   a link, from the Planes tree, the nav section, a solo
//                pane's header, a tray (its params) or any plane link in
//                the shell (./linkDrag.ts, the href's params):
//                `{ plane, params }` as JSON (a bare plane id reads too).
//                A path url not resolved yet goes as `{ href }`, read as
//                its plane once the router knows it (`writeHref`)
//   ITEM_MIME    a desk item (a plane item or a strip): `{ desk, item }`
//   PANE_MIME    a pane of a strip, from its row or its header on the stage:
//                `{ desk, item, plane }`
//
// A fourth, DESK_MIME, carries a desk id for reordering the folders; it is
// no drop for the table below.
//
// Where it lands (`Target`), from the sidebar or the stage:
//
//   { kind: "end", desk }                  a desk title: the end of the desk
//   { kind: "between", desk, index }       between items in a folder
//   { kind: "onto", desk, item, edge }     a plane item's row, or its stage
//                                          edge or half (top / bottom stacks)
//   { kind: "strip", desk, item, drop }    inside a strip (../desk/model.ts `Drop`)
//
// `planDrop` is the drag table of the task's iteration-3.md, pure: a link,
// item or pane between items is a plane item there (an item just moves);
// onto a plane item the two become a strip in its place; inside a strip it
// is a pane there. A dragged item or pane keeps its original and recent. A
// strip lands only between items. A desk holds a plane once: a drop that
// would show a plane twice in one desk does nothing. It answers the desks a drop writes, or
// null for a drop that does nothing, and that null is the one answer to
// "may this land here" (`canDrop`), for the sidebar and the stage alike.
// `dropOn` writes the plan: one desk write per desk the gesture touches.
//
// A drop on a solo plane's edge, and a new desk made of a drag, are the same
// table on a desk not made yet (`planSolo`, `planNew`): written once, the new
// desk as a create.
//
// ## One set of semantics for every source
//
// What a drag means rests on where its plane is on screen (../core/open.ts
// `whereIs`), not on what it was dragged by: a Planes tree row, a pane
// header, a desk row and a tray item say the same of one plane. A plane on
// screen moves; one that is not opens (`onScreen`):
//
//   in the current desk   it moves as its item or pane would
//   full or in the tray   it moves out of there once it lands (`from`): a
//                         tray window closes, a full plane goes to the desk
//                         it landed in
//   nowhere on screen     a link to open. A row of a saved desk dropped on
//                         the desk on screen opens its plane there, the
//                         saved desk left as it is; dropped on another saved
//                         desk it moves there, as ever (`landing`). A whole
//                         strip always moves
//
// Drops that open a plane in a spot of its own, not in a desk (the stage's
// middle, "Open in full"; the tray bar, "Open in tray"; the New desk row,
// "Open in a new desk") are the plane menu's rows (`openDropped`), a row of
// a saved desk opened as a copy: the desk is not on screen.
//
// No DOM handlers here: the stage and the sidebar own their pointer side.
// While dragging, a browser shows only the types on the drag, not the data,
// so the writers also note the drag here (`dragging`) for a drop site that
// needs to know what is coming. `endDrag` forgets it.

import {
	focusAt,
	linkAt,
	openInFull,
	openInTray,
	replaceInTray,
	trayless,
	whereIs,
} from "../core/open";
import {
	askResolve,
	currentRoute,
	focusPane,
	knownDesks,
	openDesk,
	openItem,
	openPane,
	planeLinkOf,
	shapeOfHref,
	writeDesks,
} from "../core/router";
import { flashPane } from "../pane/flash";
import { folderKey, setFolded } from "../sidebar/folders";
import { closeTrayPane, trayPlane } from "../tray/store";
import type { Desk, Drop, Edge, Item, Link, Links } from "./model";
import * as M from "./model";

/** A bare link dragged from the Planes tree or the nav section. */
export const PLANE_MIME = "application/x-nuspace-plane";

/** A desk item dragged by its row. */
export const ITEM_MIME = "application/x-nuspace-item";

/** A pane of a strip dragged by its row or its header. */
export const PANE_MIME = "application/x-nuspace-pane";

/**
 * A desk dragged by its folder's title, to reorder the desks: its id only,
 * and under its own type, so no drop site for planes takes it.
 */
export const DESK_MIME = "application/x-nuspace-desk";

/** Where on screen, outside the current desk, a dragged plane leaves once it lands (`onScreen`). */
export type From = "full" | "tray";

/** What a drag carries. */
export type Payload =
	/** `from`: where on screen it leaves; never on the transfer, `onScreen` reads it. */
	| { kind: "plane"; link: Link; from?: From }
	| { kind: "item"; desk: string; item: string }
	| { kind: "pane"; desk: string; item: string; plane: string };

/** Where a drag lands. */
export type Target =
	| { kind: "end"; desk: string }
	| { kind: "between"; desk: string; index: number }
	| { kind: "onto"; desk: string; item: string; edge: Edge }
	| { kind: "strip"; desk: string; item: string; drop: Drop };

let current: Payload | null = null;

/** The href of a dragged path url not resolved yet, read as its plane once it is (`writeHref`). */
let pendingHref = "";

/** Put a bare link (or a plane id) on a drag. */
export function writePlane(data: DataTransfer, to: string | Link): void {
	const link = typeof to === "string" ? { plane: to, params: {} } : to;
	data.effectAllowed = "move";
	data.setData(PLANE_MIME, JSON.stringify(link));
	current = { kind: "plane", link };
	pendingHref = "";
}

/**
 * Put a plane url `href` (the app's form, path and query) on a drag: a
 * permalink or a path url the router has resolved as its link, the href's
 * params with it (`writePlane`). A path url not resolved yet goes as
 * `{ href }`, the server asked at once (../core/router.ts `askResolve`):
 * until the answer lands the drag is one this page cannot read (`dragging`
 * null, the drop decides), and the drop reads it as its plane then
 * (`readDrag`). False for an href that is no plane url.
 */
export function writeHref(data: DataTransfer, href: string): boolean {
	const shape = shapeOfHref(href)?.shape;
	if (shape?.kind !== "plane" && shape?.kind !== "path") return false;
	const link = planeLinkOf(href);
	if (link) {
		writePlane(data, link);
		return true;
	}
	if (shape.kind === "path") askResolve(shape.url);
	data.effectAllowed = "move";
	data.setData(PLANE_MIME, JSON.stringify({ href }));
	current = null;
	pendingHref = href;
	return true;
}

/** Put item `item` of desk `desk` on a drag. */
export function writeItem(data: DataTransfer, desk: string, item: string): void {
	data.effectAllowed = "move";
	data.setData(ITEM_MIME, JSON.stringify({ desk, item }));
	current = { kind: "item", desk, item };
	pendingHref = "";
}

/** Put the pane showing `plane` in strip `item` of desk `desk` on a drag. */
export function writePane(data: DataTransfer, desk: string, item: string, plane: string): void {
	data.effectAllowed = "move";
	data.setData(PANE_MIME, JSON.stringify({ desk, item, plane }));
	current = { kind: "pane", desk, item, plane };
	pendingHref = "";
}

/** The kind of drag, off its types: readable while dragging. Null for anything else. */
export function dragKind(data: DataTransfer | null): Payload["kind"] | null {
	const types = data ? [...data.types] : [];
	if (types.includes(PANE_MIME)) return "pane";
	if (types.includes(ITEM_MIME)) return "item";
	if (types.includes(PLANE_MIME)) return "plane";
	return null;
}

function parse(raw: string): Record<string, unknown> | null {
	try {
		const v = JSON.parse(raw) as unknown;
		return v && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, unknown>) : null;
	} catch {
		return null;
	}
}

const text = (v: unknown): v is string => typeof v === "string" && !!v;

/** What a drag carries, readable on drop only. Null for anything else or a bad payload. */
export function readDrag(data: DataTransfer | null): Payload | null {
	if (!data) return null;
	const pane = data.getData(PANE_MIME);
	if (pane) {
		const r = parse(pane);
		return r && text(r.desk) && text(r.item) && text(r.plane)
			? { kind: "pane", desk: r.desk, item: r.item, plane: r.plane }
			: null;
	}
	const item = data.getData(ITEM_MIME);
	if (item) {
		const r = parse(item);
		return r && text(r.desk) && text(r.item) ? { kind: "item", desk: r.desk, item: r.item } : null;
	}
	const plane = data.getData(PLANE_MIME);
	if (!plane) return null;
	if (!plane.startsWith("{")) return { kind: "plane", link: { plane, params: {} } };
	const r = parse(plane);
	if (r && !text(r.plane) && text(r.href)) {
		const link = planeLinkOf(r.href);
		return link ? { kind: "plane", link } : null;
	}
	if (!r || !text(r.plane)) return null;
	const params: Record<string, string> = {};
	if (r.params && typeof r.params === "object") {
		for (const [k, v] of Object.entries(r.params)) if (typeof v === "string") params[k] = v;
	}
	return { kind: "plane", link: { plane: r.plane, params } };
}

/**
 * The drag this page started and has not ended, or null: as it lands, by
 * where its plane is on screen now (`onScreen`).
 */
export function dragging(): Payload | null {
	if (!current && pendingHref) {
		const link = planeLinkOf(pendingHref);
		if (link) current = { kind: "plane", link };
	}
	return current && onScreen(current);
}

const bareLink = (link: Link) => Object.keys(link.params).length === 0;

/**
 * A drag as it lands, by where its plane is on screen (see the top): a plane
 * the current desk shows becomes its item or pane, a plane full or in the
 * tray says so (`from`) with the params it shows there. The rest as it is.
 */
export function onScreen(payload: Payload): Payload {
	if (payload.kind !== "plane") return payload;
	const { plane } = payload.link;
	const where = whereIs(plane);
	if (where.kind === "desk") {
		const { desk, item } = where;
		return item.kind === "strip"
			? { kind: "pane", desk, item: item.id, plane }
			: { kind: "item", desk, item: item.id };
	}
	if (where.kind === "full" || where.kind === "tray") {
		const link = bareLink(payload.link) ? linkAt(plane, where) : payload.link;
		return { kind: "plane", link, from: where.kind };
	}
	return payload.from ? { kind: "plane", link: payload.link } : payload;
}

/** The desk on screen: the current one, "" on anything else. */
function deskOnScreen(): string {
	const route = currentRoute();
	return route.kind === "desk" || route.kind === "item" ? route.desk : "";
}

/**
 * A drag as it lands in a desk (`onStage`: one on screen, the current desk
 * or a new one gone to): `onScreen`, and an item or pane of another desk
 * opened as its plane, that desk left as it is (see the top). Not a whole
 * strip, nor a plane the desk on screen shows already: that one stays, so
 * the table refuses it.
 */
export function landing(payload: Payload, onStage: boolean): Payload {
	const p = onScreen(payload);
	if (p.kind === "plane" || !onStage || p.desk === deskOnScreen()) return p;
	const link = linkOfDrag(p);
	if (!link || whereIs(link.plane).kind === "desk") return p;
	return onScreen({ kind: "plane", link });
}

/** `landing` on `target`: on stage when its desk is the one on screen. */
function landsOn(payload: Payload, target: Target): Payload {
	return landing(payload, target.desk !== "" && target.desk === deskOnScreen());
}

/** What a drop of `payload` on `target` says (`dropDoes`), the drag as it lands there. */
export function dropSays(payload: Payload | null, target: Target): { does: Does; label: string } {
	return dropDoes(payload && landsOn(payload, target), target);
}

/** Forget the drag: on drag end. */
export function endDrag(): void {
	current = null;
	pendingHref = "";
}

// -- The drag table (pure) ----------------------------------------------------

/** What a drag carries once lifted: its links, the desk it leaves, and for an item move, the item. */
type Lifted = {
	links: Links;
	width?: number;
	from: { id: string; desk: Desk } | null;
	item: Item | null;
};

function lift(desks: Record<string, Desk>, payload: Payload): Lifted | null {
	if (payload.kind === "plane") {
		return { links: { original: payload.link }, from: null, item: null };
	}
	const source = desks[payload.desk];
	if (!source) return null;
	if (payload.kind === "item") {
		const taken = M.takeItem(source, payload.item);
		if (!taken) return null;
		const links =
			taken.item.kind === "plane" ? taken.item : { original: { plane: "", params: {} } };
		return {
			links,
			from: { id: payload.desk, desk: taken.desk },
			item: taken.item,
		};
	}
	const taken = M.takePane(source, payload.item, payload.plane);
	if (!taken) return null;
	return {
		links: taken.pane,
		width: taken.width,
		from: { id: payload.desk, desk: taken.desk },
		item: null,
	};
}

/** The planes a lifted drag shows. */
function planesOf(lifted: Lifted): string[] {
	return lifted.item
		? M.shownLinks(lifted.item).map((l) => l.plane)
		: [M.shown(lifted.links).plane];
}

/** Whether `desk` shows any of `planes`, in any item. */
function holds(desk: Desk, planes: readonly string[]): boolean {
	return desk.items.some((item) => M.shownLinks(item).some((l) => planes.includes(l.plane)));
}

/** The desk a drop on `target` lands in, the dragged thing taken out of it when it comes from there. */
function landingDesk(desks: Record<string, Desk>, lifted: Lifted, target: Target): Desk {
	return lifted.from?.id === target.desk ? lifted.from.desk : desks[target.desk];
}

/**
 * The desks a drop writes, by id, or null when it does nothing (an unknown
 * desk, item or pane, a strip dragged anywhere but between items, a drop
 * onto itself, a plane the target desk shows already).
 */
export function planDrop(
	desks: Record<string, Desk>,
	payload: Payload,
	target: Target,
	random: () => number = Math.random,
): Record<string, Desk> | null {
	const into = desks[target.desk];
	if (!into) return null;
	// Within one item: a pane moved in its own strip, an item onto itself.
	if (payload.kind !== "plane" && payload.desk === target.desk) {
		if (target.kind === "strip" && payload.kind === "pane" && payload.item === target.item) {
			const next = M.movePane(into, target.item, payload.plane, target.drop);
			return next === into ? null : { [target.desk]: next };
		}
		if (payload.kind === "item") {
			if (target.kind !== "end" && target.kind !== "between") {
				if (payload.item === target.item) return null;
			} else {
				const index = target.kind === "end" ? into.items.length : target.index;
				const next = M.moveItem(into, payload.item, index);
				return next === into ? null : { [target.desk]: next };
			}
		}
	}
	const lifted = lift(desks, payload);
	if (!lifted) return null;
	const strip = lifted.item?.kind === "strip";
	if (strip && target.kind !== "end" && target.kind !== "between") return null;
	const same = lifted.from?.id === target.desk;
	const base = landingDesk(desks, lifted, target);
	if (holds(base, planesOf(lifted))) return null;
	let next: Desk;
	if (target.kind === "end" || target.kind === "between") {
		// A pane leaves its strip in place, so the index as drawn still holds.
		const index = target.kind === "end" ? base.items.length : target.index;
		if (lifted.item) next = M.putItem(base, lifted.item, index, random);
		else {
			const id = M.mintItemId(base, random);
			next = M.addItem(base, { id, kind: "plane", ...lifted.links }, index);
		}
	} else if (target.kind === "onto") {
		next = M.makeStrip(base, target.item, lifted.links, target.edge);
	} else {
		next = M.addPane(base, target.item, lifted.links, target.drop, lifted.width);
	}
	if (next === base) return null;
	if (same || !lifted.from) return { [target.desk]: next };
	return { [target.desk]: next, [lifted.from.id]: lifted.from.desk };
}

// -- What a drop says --------------------------------------------------------

/** What a drop does, the one word every drop site shows it by. */
export type Does = "pin" | "move" | "side" | "column" | "place";

/**
 * What a drop of `payload` on `target` does, and its label: the same words
 * on the stage and in the sidebar.
 *
 *   between items, the end    "Pin" a plane not on screen as an item of
 *                             its own, "Move here" for an item or pane
 *                             already on a desk, or a plane on screen
 *   onto a plane item         "Open to the side" on a side, as the menu
 *                             says it, "Place above" /
 *                             "Place below" on a half: a strip of the two
 *   in a strip                "New column", "Place above" / "Place below",
 *                             "Add to column" at a column's bottom
 */
export function dropDoes(payload: Payload | null, target: Target): { does: Does; label: string } {
	const place = (edge: Edge) =>
		edge === "top"
			? { does: "place" as const, label: "Place above" }
			: { does: "place" as const, label: "Place below" };
	if (target.kind === "end" || target.kind === "between") {
		return payload && (payload.kind !== "plane" || payload.from)
			? { does: "move", label: "Move here" }
			: { does: "pin", label: "Pin" };
	}
	if (target.kind === "onto") {
		return target.edge === "left" || target.edge === "right"
			? { does: "side", label: OPEN_TO_THE_SIDE }
			: place(target.edge);
	}
	const drop = target.drop;
	if ("column" in drop) return { does: "place", label: "Add to column" };
	if ("plane" in drop && (drop.edge === "top" || drop.edge === "bottom")) return place(drop.edge);
	return { does: "column", label: "New column" };
}

/** A drop on a side of a plane item or a solo plane: the plane menu's words for it. */
export const OPEN_TO_THE_SIDE = "Open to the side";

/** A whole strip lands only between items. */
export const NO_NESTING = "Strips don't nest";

/** A desk shows a plane once: a drop of one it shows already. */
export const ALREADY_IN_DESK = "Already in this desk";

/**
 * Why the drag table refuses `payload` on `target`, said to the user: a
 * strip anywhere but between items, a plane the desk shows already. Null for
 * a drop that lands, and for one that only changes nothing (onto itself,
 * back where it is), which shows nothing at all.
 */
export function refusal(
	desks: Record<string, Desk>,
	payload: Payload,
	target: Target,
): string | null {
	const into = desks[target.desk];
	if (!into || planDrop(desks, payload, target)) return null;
	const lifted = lift(desks, payload);
	if (!lifted) return null;
	const between = target.kind === "end" || target.kind === "between";
	if (lifted.item?.kind === "strip" && !between) return NO_NESTING;
	// A move inside its own item, or of an item along its own desk, changes nothing.
	if (payload.kind !== "plane" && payload.desk === target.desk) {
		const self =
			payload.kind === "item"
				? between || ("item" in target && target.item === payload.item)
				: target.kind === "strip" && target.item === payload.item;
		if (self) return null;
	}
	return holds(landingDesk(desks, lifted, target), planesOf(lifted)) ? ALREADY_IN_DESK : null;
}

/** Why `payload` may not land on `target` (`refusal`), off the desks this page knows. */
export function whyNot(payload: Payload | null, target: Target): string | null {
	const desks = knownDesks();
	return payload && desks ? refusal(desks, landsOn(payload, target), target) : null;
}

/**
 * Whether `payload` may land on `target`: whether the drag table writes
 * anything for it. A drag whose payload this page cannot read yet (another
 * window's) may: the drop decides.
 */
export function canDrop(payload: Payload | null, target: Target): boolean {
	const desks = knownDesks();
	return !payload || !desks || planDrop(desks, landsOn(payload, target), target) !== null;
}

/**
 * The desks a drop on a solo plane's `edge` writes: desk `id`, new, of the
 * solo plane and the dropped one in a strip (side by side, or stacked for
 * top / bottom), and the desk
 * the dragged item or pane leaves. Null when no strip comes of it (the solo
 * plane itself, a whole strip).
 */
export function planSolo(
	desks: Record<string, Desk>,
	payload: Payload,
	solo: Link,
	edge: Edge,
	id: string,
	random: () => number = Math.random,
): Record<string, Desk> | null {
	const empty: Desk = { name: M.NEW_DESK_NAME, items: [] };
	const first = M.mintItemId(empty, random);
	const fresh = M.addItem(empty, { id: first, kind: "plane", original: solo }, 0);
	const plan = planDrop(
		{ ...desks, [id]: fresh },
		payload,
		{ kind: "onto", desk: id, item: first, edge },
		random,
	);
	return plan?.[id]?.items[0]?.kind === "strip" ? plan : null;
}

/**
 * The desks a new desk `id` made of `payload` writes: the desk, named
 * "Untitled", holding it as its one item, and the desk a dragged item or
 * pane leaves. Null when nothing lands (an unknown item or pane).
 */
export function planNew(
	desks: Record<string, Desk>,
	payload: Payload,
	id: string,
	random: () => number = Math.random,
): Record<string, Desk> | null {
	const empty: Desk = { name: M.NEW_DESK_NAME, items: [] };
	return planDrop({ ...desks, [id]: empty }, payload, { kind: "end", desk: id }, random);
}

/** Whether a solo plane `plane` takes `payload` beside it (`planSolo`). */
export function canDropOnSolo(payload: Payload | null, plane: string): boolean {
	const desks = knownDesks();
	if (!payload || !desks) return true;
	return planSolo(desks, landing(payload, true), { plane, params: {} }, "right", "") !== null;
}

/**
 * A drag dropped on a solo plane's `edge`: the new desk of the two
 * (`planSolo`) written, opened with the dropped one focused.
 */
export function dropOnSolo(dragged: Payload, solo: Link, edge: Edge): void {
	const desks = knownDesks();
	if (!desks) return;
	const payload = landing(dragged, true);
	const id = M.mintDeskId((x) => !!desks[x]);
	const plan = planSolo(desks, payload, solo, edge, id);
	if (!plan) return;
	writeDesks(plan);
	focusDropped(desks, payload, id, (plan[id].items[0] as M.Item).id);
	openDesk(id);
	if (payload.kind === "plane" && payload.from === "tray") closeTrayPane(payload.link.plane);
}

/** Focus the pane a drop of `payload` made in strip `item` of desk `desk`. */
function focusDropped(
	desks: Record<string, Desk>,
	payload: Payload,
	desk: string,
	item: string,
): void {
	const lifted = lift(desks, payload);
	if (lifted) focusPane(desk, item, M.shown(lifted.links).plane);
}

/**
 * A drag dropped on `target`: the drag table, written, the drag as it
 * lands (`landing`). A pane landing in a strip, or a strip made from a
 * plane item, is focused there. A plane from the tray leaves it; one full
 * goes to the desk it landed in, shown there.
 */
export function dropOn(dragged: Payload, target: Target): void {
	const desks = knownDesks();
	const payload = landsOn(dragged, target);
	const plan = desks && planDrop(desks, payload, target);
	if (!plan) return;
	writeDesks(plan);
	if (target.kind === "strip" || target.kind === "onto") {
		focusDropped(desks, payload, target.desk, target.item);
	}
	if (payload.kind !== "plane" || !payload.from) return;
	const { plane } = payload.link;
	if (payload.from === "tray") closeTrayPane(plane);
	else showIn(target.desk, plan[target.desk], plane);
}

/** Go to desk `id` (`desk` as written) with the pane showing `plane` on screen, flashed. */
function showIn(id: string, desk: Desk, plane: string): void {
	const item = desk.items.find((i) => M.shownLinks(i).some((l) => l.plane === plane));
	if (!item) openDesk(id);
	else if (item.kind === "strip") openPane(id, item.id, plane);
	else openItem(id, item.id);
	flashPane(plane);
}

// -- Drops that open ----------------------------------------------------------

/** Where a drop opens a plane on a spot of its own: the plane menu's rows. */
export type OpenSpot = "full" | "tray" | "desk";

/**
 * The link a drag shows: a plane's, a plane item's, a pane's. Null for a
 * whole strip, or an item or pane this page does not know.
 */
export function linkOfDrag(payload: Payload): Link | null {
	if (payload.kind === "plane") return payload.link;
	const desks = knownDesks();
	const lifted = desks && lift(desks, payload);
	if (!lifted || lifted.item?.kind === "strip") return null;
	return M.shown(lifted.links);
}

/**
 * Whether a drop of `payload` opens on `spot`: a new desk takes any, full
 * and the tray a drag that shows a plane, the tray one that may go there (../core/open.ts `trayless`). A
 * drag this page cannot read yet (another window's) may: the drop decides.
 */
export function canOpen(payload: Payload | null, spot: OpenSpot): boolean {
	if (!payload || spot === "desk") return true;
	const link = linkOfDrag(payload);
	if (!link) return false;
	return spot !== "tray" || !trayless(link.plane);
}

/**
 * A drop that opens `payload`'s plane on `spot`, as the plane menu's row
 * does (../core/open.ts): "Open in full", "Open in tray", "Open in a new
 * desk". A plane in that spot already (full, the tray) is focused there,
 * flashed. One not on screen opens with the params it was dragged with: a
 * saved desk's row leaves that desk as it is. A new desk takes a copy of
 * the plane, as the menu's does, or a whole strip moved there (`planNew`).
 */
export function openDropped(payload: Payload, spot: OpenSpot): void {
	const link = linkOfDrag(payload);
	const plane = link?.plane ?? "";
	const where = whereIs(plane);
	if (spot !== "desk" && where.kind === spot) {
		focusAt(plane, where);
		return;
	}
	const off = where.kind === "none";
	if (spot === "full") {
		if (link) openInFull(off ? link : plane);
	} else if (spot === "tray") {
		if (!link || trayless(plane)) return;
		if (off) trayPlane(link);
		else openInTray(plane);
	} else {
		const desks = knownDesks();
		if (!desks) return;
		const what: Payload = link
			? { kind: "plane", link: off ? link : linkAt(plane, where) }
			: payload;
		const id = M.mintDeskId((x) => !!desks[x]);
		const plan = planNew(desks, what, id);
		if (!plan) return;
		if (where.kind === "tray") closeTrayPane(plane);
		writeDesks(plan);
		setFolded(folderKey(id), false);
		openDesk(id);
	}
}

/**
 * A drop on the tray window `tray`: the window shows the dragged plane in
 * place (../core/open.ts `replaceInTray`). A whole strip shows no plane.
 */
export function dropOnTray(payload: Payload, tray: string): void {
	const link = linkOfDrag(payload);
	if (link) replaceInTray(tray, link);
}
