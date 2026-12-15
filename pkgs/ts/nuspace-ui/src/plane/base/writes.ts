// Where every write a plane makes goes: to the owner of what it writes.
//
//   the space (membership, core order)
//       SpaceRef, whatever the plane: remove, transfer, and under List
//       create (at an anchor, one core commit) and move (a cell's source
//       and its run are its frame's, ../../cellframe/CellFrame.tsx, SpaceRef
//       too)
//   the plane's State (its rows)
//       the PlaneRef's own requests, which its prog handles:
//       `arrangement.reorder`, and under Layout `membership.add`, which
//       writes both (the prog makes the cell and places it), answered by
//       `membership.added`
//
// So the arrangement decides two things: what a reorder sends (Layout the
// whole new rows, List one SpaceRef `move` per cell that changes place)
// and where an add goes (List an anchor, Layout the rows). The editor (./Plane.tsx) and the phone's face
// (../phone/PhonePlane.tsx) only call these.

import type { Path } from "@nustackdev/ui-core";
import { type Anchor, removeNodes, send } from "../../space/ref";
import { readingOrder, withNewCell } from "../arrangement/layout/model";
import { type ArrangementKind, emitPlane } from "./ref";
import type { LayoutRow } from "./types";
import { ARRANGEMENT, MEMBERSHIP } from "./wire";

/** How the cells are arranged: List or Layout, none for a plane that only runs. */
export type Arrangement = ArrangementKind | null;

/** One cell's move in a List: where it goes among its siblings. */
export type Move = { id: string } & Anchor;

/**
 * The moves that turn the order `from` into `to`, one per cell out of
 * place, each after the cell `to` puts before it (before the first for the
 * top). Both hold the same ids. Few: a block moved one step is one move.
 */
export function movesTo(from: readonly string[], to: readonly string[]): Move[] {
	const now = [...from];
	const out: Move[] = [];
	for (let i = 0; i < to.length; i++) {
		if (now[i] === to[i]) continue;
		const id = to[i];
		now.splice(now.indexOf(id), 1);
		now.splice(i, 0, id);
		out.push(i === 0 ? { id, before: now[1] } : { id, after: to[i - 1] });
	}
	return out;
}

export type PlaneWrites = {
	arrangement: Arrangement;
	/** A cell made from `spec` ("" for the starter) after `after`, at the top for null. Answered under `token`. */
	create(token: string, spec: string, after: string | null, layout: readonly LayoutRow[]): void;
	remove(ids: string[]): void;
	/** The arrangement's reorder: the new rows, whatever moved. */
	arrange(from: readonly LayoutRow[], to: readonly LayoutRow[]): void;
	/** To another plane, at its end. */
	transfer(id: string, to: string): void;
};

/** The writes of the plane `plane` drawn at `path`, arranged as `arrangement`. */
export function planeWrites(path: Path, plane: string, arrangement: Arrangement): PlaneWrites {
	return {
		arrangement,
		create: (token, spec, after, layout) => {
			const named = spec ? { spec } : {};
			if (arrangement === "layout") {
				emitPlane(path, MEMBERSHIP.add, { token, at: withNewCell(layout, token, after), ...named });
				return;
			}
			const first = readingOrder(layout)[0];
			const anchor: Anchor = after !== null ? { after } : first ? { before: first } : {};
			send("create", { token, parent: plane, kind: "cell", ...named, ...anchor });
		},
		remove: (ids) => removeNodes(ids, plane),
		arrange: (from, to) => {
			if (arrangement === "layout") emitPlane(path, ARRANGEMENT.reorder, { rows: [...to] });
			else if (arrangement === "list")
				for (const m of movesTo(readingOrder(from), readingOrder(to)))
					send("move", { parent: plane, ...m });
		},
		transfer: (id, to) => send("transfer", { id, parent: plane, to }),
	};
}
