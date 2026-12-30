// Where a drag lands, and what it does there: one table for the sidebar, the
// stage and the tray.
//
//   { kind: "end", desk }                the end of a desk
//   { kind: "between", desk, index }     between two items
//   { kind: "onto", desk, item, edge }   beside a Cell alone, above or below it
//   { kind: "strip", desk, item, drop }  in a strip (./model.ts `Drop`)
//
// `planDrop` is the table, and pure. A Cell, an item or a pane between items is
// a Cell alone there, and an item just moves. Onto a Cell alone the two become a
// strip in its place. In a strip it is a pane there. An item or a pane keeps its
// original and its recent. A strip lands only between items. A desk shows a Cell
// once, so a drop that would show it twice does nothing. The answer is the desks
// that the drop writes, or null for one that does nothing, and that null is also
// what says that something may not land there (`canDrop`).
//
// A drop beside a Cell that shows by itself, and a new desk, are the same table
// on a desk that is not made yet (`planSolo`, `planNew`).
//
// What a drag means goes by where its Cell shows (../core/open.ts), and not by
// what it was dragged by (`onScreen`):
//
//   on the desk that shows    it moves, as its item or its pane would
//   by itself                 it moves to the desk, and the window goes there
//   in the tray               it moves to the desk, and its window closes
//   nowhere                   it opens. A row of another desk dropped on the one
//                             that shows opens there too, and that other desk
//                             keeps it. On a desk that doesn't show it moves
//                             there. A whole strip always moves
//
// On the tray a drag is one Cell: on the bar it gets a window, and on a window
// it takes the place of what that shows. It leaves the desk that shows.
//
// No events here: the stage, the sidebar and the tray have their own.

import { knownDesks, writeDesks } from "../core/desks";
import {
	openInFull,
	openInNewDesk,
	openInTray,
	replaceInTray,
	staysOnStage,
	whereIs,
	withParams,
} from "../core/open";
import { currentDesk, focusPane, openDesk, openItem, openPane } from "../core/router";
import type { Desk, Item, Link, Links } from "../core/wire";
import type { Payload } from "../drag/payload";
import { closeTrayWindow, getTrays, openWindows } from "../tray/store";
import { revealViewer } from "../viewer/reveal";
import type { Drop, Edge } from "./model";
import * as M from "./model";

/** Where a drag lands. */
export type Target =
	| { kind: "end"; desk: string }
	| { kind: "between"; desk: string; index: number }
	| { kind: "onto"; desk: string; item: string; edge: Edge }
	| { kind: "strip"; desk: string; item: string; drop: Drop };

/** A drag as it lands. `from` is where a Cell shows that leaves it, but for a desk. */
type Landing = Payload | { kind: "link"; link: Link; from: "full" | "tray" };

type Desks = Record<string, Desk>;

/** A drag as it lands, by where its Cell shows. */
export function onScreen(payload: Payload): Landing {
	if (payload.kind !== "link") return payload;
	const { cell } = payload.link;
	const where = whereIs(cell);
	if (where.kind === "desk") {
		const { desk, item } = where;
		return item.kind === "strip"
			? { kind: "pane", desk, item: item.id, cell }
			: { kind: "item", desk, item: item.id };
	}
	const link = withParams(payload.link, where);
	return where.kind === "none" ? { kind: "link", link } : { kind: "link", link, from: where.kind };
}

/** A drag as it lands on a desk, `shows` when that is the one on the stage, or will be. */
function landing(payload: Payload, shows: boolean): Landing {
	const lands = onScreen(payload);
	if (lands.kind === "link" || !shows || lands.desk === currentDesk()) return lands;
	const link = linkOfDrag(lands);
	// One that the desk shows already stays, so the table refuses it.
	return link && whereIs(link.cell).kind !== "desk" ? onScreen({ kind: "link", link }) : lands;
}

function landsOn(payload: Payload, target: Target): Landing {
	return landing(payload, target.desk === currentDesk());
}

/** What a drop on `target` says. `payload` is null for a drag that can't be read yet. */
export function dropSays(payload: Payload | null, target: Target): Said {
	return dropDoes(payload && landsOn(payload, target), target);
}

// -- The drag table (pure) ----------------------------------------------------

/** What a drag carries once lifted: its links, the desk it leaves, and for an item move, the item. */
type Lifted = {
	links: Links;
	width?: number;
	from: { id: string; desk: Desk } | null;
	item: Item | null;
};

function lift(desks: Desks, payload: Landing): Lifted | null {
	if (payload.kind === "link") {
		return { links: { original: payload.link }, from: null, item: null };
	}
	const source = desks[payload.desk];
	if (!source) return null;
	if (payload.kind === "item") {
		const taken = M.takeItem(source, payload.item);
		if (!taken) return null;
		const links = taken.item.kind === "cell" ? taken.item : { original: { cell: "", params: {} } };
		return {
			links,
			from: { id: payload.desk, desk: taken.desk },
			item: taken.item,
		};
	}
	const taken = M.takePane(source, payload.item, payload.cell);
	if (!taken) return null;
	return {
		links: taken.pane,
		width: taken.width,
		from: { id: payload.desk, desk: taken.desk },
		item: null,
	};
}

/** The cells a lifted drag shows. */
function cellsOf(lifted: Lifted): string[] {
	return lifted.item ? M.shownLinks(lifted.item).map((l) => l.cell) : [M.shown(lifted.links).cell];
}

/** Whether `desk` shows any of `cells`, in any item. */
function holds(desk: Desk, cells: readonly string[]): boolean {
	return desk.items.some((item) => M.shownLinks(item).some((l) => cells.includes(l.cell)));
}

/** The desk a drop on `target` lands in, the dragged thing taken out of it when it comes from there. */
function landingDesk(desks: Desks, lifted: Lifted, target: Target): Desk {
	return lifted.from?.id === target.desk ? lifted.from.desk : desks[target.desk];
}

/**
 * The desks a drop writes, by id, or null when it does nothing (an unknown
 * desk, item or pane, a strip dragged anywhere but between items, a drop
 * onto itself, a cell the target desk shows already).
 */
export function planDrop(
	desks: Desks,
	payload: Landing,
	target: Target,
	random: () => number = Math.random,
): Desks | null {
	const into = desks[target.desk];
	if (!into) return null;
	// Within one item: a pane moved in its own strip, an item onto itself.
	if (payload.kind !== "link" && payload.desk === target.desk) {
		if (target.kind === "strip" && payload.kind === "pane" && payload.item === target.item) {
			const next = M.movePane(into, target.item, payload.cell, target.drop);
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
	if (holds(base, cellsOf(lifted))) return null;
	let next: Desk;
	if (target.kind === "end" || target.kind === "between") {
		// A pane leaves its strip in place, so the index as drawn still holds.
		const index = target.kind === "end" ? base.items.length : target.index;
		if (lifted.item) next = M.putItem(base, lifted.item, index, random);
		else {
			const id = M.mintItemId(base, random);
			next = M.addItem(base, { id, kind: "cell", ...lifted.links }, index);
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

/** What a drop does, in a word: what its glyph goes by. */
export type Does = "pin" | "move" | "side" | "column" | "place";

export type Said = { does: Does; label: string };

/** A whole strip lands only between items. */
export const NO_NESTING = "Strips don't nest";

/** A desk shows a Cell once. */
export const ALREADY_IN_DESK = "Already in this desk";

/** What a drop does, the same words on the stage and in the sidebar. */
export function dropDoes(payload: Landing | null, target: Target): Said {
	if (target.kind === "end" || target.kind === "between") {
		const moves = payload && (payload.kind !== "link" || "from" in payload);
		return moves ? { does: "move", label: "Move here" } : { does: "pin", label: "Pin" };
	}
	const at = target.kind === "onto" ? target : target.drop;
	if ("column" in at) return { does: "place", label: "Add to column" };
	if ("edge" in at && at.edge === "top") return { does: "place", label: "Place above" };
	if ("edge" in at && at.edge === "bottom") return { does: "place", label: "Place below" };
	return target.kind === "onto"
		? { does: "side", label: "Open to the side" }
		: { does: "column", label: "New column" };
}

/**
 * Why the table refuses a drop: a strip anywhere but between items, or a Cell
 * that the desk shows already. Null for one that lands, and for one that only
 * changes nothing (onto itself, back where it is), which shows nothing at all.
 */
export function refusal(desks: Desks, payload: Landing, target: Target): string | null {
	const into = desks[target.desk];
	if (!into || planDrop(desks, payload, target)) return null;
	const lifted = lift(desks, payload);
	if (!lifted) return null;
	const between = target.kind === "end" || target.kind === "between";
	if (lifted.item?.kind === "strip" && !between) return NO_NESTING;
	// A move inside its own item, or of an item along its own desk, changes nothing.
	if (payload.kind !== "link" && payload.desk === target.desk) {
		const self =
			payload.kind === "item"
				? between || target.item === payload.item
				: target.kind === "strip" && target.item === payload.item;
		if (self) return null;
	}
	return holds(landingDesk(desks, lifted, target), cellsOf(lifted)) ? ALREADY_IN_DESK : null;
}

/** Why `payload` may not land on `target`, off the desks as they are. */
export function whyNot(payload: Payload | null, target: Target): string | null {
	const desks = knownDesks();
	return payload && desks ? refusal(desks, landsOn(payload, target), target) : null;
}

/** Whether `payload` may land on `target`. One of another window may: the drop decides. */
export function canDrop(payload: Payload | null, target: Target): boolean {
	const desks = knownDesks();
	return !payload || !desks || planDrop(desks, landsOn(payload, target), target) !== null;
}

// -- On a desk that is not made yet ----------------------------------------------

const newDesk = (): Desk => ({ name: M.NEW_DESK_NAME, items: [] });

/**
 * The desks that a drop beside a Cell that shows by itself writes: `id`, new,
 * with the two in a strip, and the one that the item or pane leaves. Null when
 * no strip comes of it: the same Cell, or a whole strip.
 */
function planSolo(
	desks: Desks,
	payload: Landing,
	solo: Link,
	edge: Edge,
	id: string,
): Desks | null {
	const item = M.mintItemId(newDesk());
	const fresh = M.addItem(newDesk(), { id: item, kind: "cell", original: solo }, 0);
	const target: Target = { kind: "onto", desk: id, item, edge };
	const plan = planDrop({ ...desks, [id]: fresh }, payload, target);
	return plan?.[id].items[0]?.kind === "strip" ? plan : null;
}

/** The desks that a new desk `id` with `payload` on it writes. Null when nothing lands. */
function planNew(desks: Desks, payload: Landing, id: string): Desks | null {
	return planDrop({ ...desks, [id]: newDesk() }, payload, { kind: "end", desk: id });
}

/** Why nothing goes beside a Cell that shows by itself, null for one that may, or that is it. */
export function whyNotOnSolo(payload: Payload | null): string | null {
	return payload && !linkOfDrag(payload) ? NO_NESTING : null;
}

/** Whether `payload` may go beside `cell`, which shows by itself. */
export function canDropOnSolo(payload: Payload | null, cell: string): boolean {
	const desks = knownDesks();
	if (!payload || !desks) return true;
	return planSolo(desks, landing(payload, true), { cell, params: {} }, "right", "") !== null;
}

/** Put `dragged` beside a Cell that shows by itself: a new desk of the two, which is gone to. */
export function dropOnSolo(dragged: Payload, solo: Link, edge: Edge): void {
	const desks = knownDesks();
	if (!desks) return;
	const payload = landing(dragged, true);
	const id = M.mintDeskId((one) => !!desks[one]);
	const plan = planSolo(desks, payload, solo, edge, id);
	if (!plan) return;
	writeDesks(plan);
	focusDropped(desks, payload, id, plan[id].items[0].id);
	openDesk(id);
}

// -- Doing it ---------------------------------------------------------------------

/** Give the pane that a drop made the focus. */
function focusDropped(desks: Desks, payload: Landing, desk: string, item: string): void {
	const lifted = lift(desks, payload);
	if (lifted) focusPane(desk, item, M.shown(lifted.links).cell);
}

/** Do what a drop on `target` does. */
export function dropOn(dragged: Payload, target: Target): void {
	const desks = knownDesks();
	const payload = landsOn(dragged, target);
	const plan = desks && planDrop(desks, payload, target);
	if (!plan) return;
	writeDesks(plan);
	if (target.kind === "strip" || target.kind === "onto")
		focusDropped(desks, payload, target.desk, target.item);
	if (payload.kind !== "link" || !("from" in payload)) return;
	const { cell } = payload.link;
	if (payload.from === "tray") closeTrayWindow(cell);
	else showIn(target.desk, plan[target.desk], cell);
}

/** Go to the desk `id`, to the item that shows `cell`. */
function showIn(id: string, desk: Desk, cell: string): void {
	const item = desk.items.find((one) => M.shownLinks(one).some((link) => link.cell === cell));
	if (item?.kind === "strip") openPane(id, item.id, cell);
	else if (item) openItem(id, item.id);
	revealViewer(cell, true);
}

/** The link that a drag shows. Null for a whole strip, or what is gone from its desk. */
export function linkOfDrag(payload: Payload): Link | null {
	if (payload.kind === "link") return payload.link;
	const desks = knownDesks();
	const lifted = desks && lift(desks, payload);
	return !lifted || lifted.item?.kind === "strip" ? null : M.shown(lifted.links);
}

/** Only one Cell can show by itself. */
export const NO_STRIP_IN_FULL = "A strip can't open in full";

/** Why `payload` can't show by itself, null for one that can. One of another window may: the drop decides. */
export function whyNotInFull(payload: Payload | null): string | null {
	return payload && !linkOfDrag(payload) ? NO_STRIP_IN_FULL : null;
}

/** Whether it shows by itself already, so that a drop changes nothing. */
export function idleInFull(payload: Payload | null): boolean {
	const link = payload && linkOfDrag(payload);
	return !!link && whereIs(link.cell).kind === "full";
}

/** Have what is dragged show by itself. The desk it is on keeps it. */
export function dropInFull(payload: Payload): void {
	const link = linkOfDrag(payload);
	if (link) openInFull(link);
}

/** Why the tray refuses a drag: a whole strip, or home, as there is nothing else to show. */
export const NO_STRIP_IN_TRAY = "A strip can't go to the tray";
export const NO_HOME_IN_TRAY = "Home can't go to the tray";

/** Why `payload` may not go to the tray, null for one that may. */
export function whyNotInTray(payload: Payload | null): string | null {
	if (!payload) return null;
	const link = linkOfDrag(payload);
	if (!link) return NO_STRIP_IN_TRAY;
	return staysOnStage(link.cell) ? NO_HOME_IN_TRAY : null;
}

/** Whether a drop changes nothing: on the own window of its Cell, or on the bar while that is open. */
export function idleInTray(payload: Payload | null, on: string | null): boolean {
	const cell = payload && linkOfDrag(payload)?.cell;
	return !!cell && (on === null ? openWindows(getTrays()).includes(cell) : on === cell);
}

/** Have what is dragged in a window of the tray: its own, or that of `on` in place of what it shows. */
export function dropInTray(payload: Payload, on: string | null): void {
	const link = linkOfDrag(payload);
	if (!link) return;
	if (on === null) openInTray(link);
	else replaceInTray(on, link);
}

/** Make a new desk of what is dragged, and go there. A whole strip moves there, and of a Cell its desk keeps it. */
export function dropInNewDesk(payload: Payload): void {
	const link = linkOfDrag(payload);
	const desks = knownDesks();
	if (link) openInNewDesk(link);
	else if (desks) {
		const id = M.mintDeskId((one) => !!desks[one]);
		const plan = planNew(desks, payload, id);
		if (!plan) return;
		writeDesks(plan);
		openDesk(id);
	}
}
