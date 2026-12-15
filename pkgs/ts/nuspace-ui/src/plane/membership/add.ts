// Membership add: a new cell in the plane, where its arrangement says.
//
//   Layout   the PlaneRef's `membership.add` with the token on its own row in
//            place, whole rows: the prog makes the cell and places it,
//            answered by `membership.added`
//   List,    a SpaceRef `create` anchored on its neighbour, one core commit:
//   none     after the cell named, else before the first, else at the end
//
// The token comes back with the id the server minted (../base/api.ts), so
// the caret aims at a known cell rather than one guessed from a position.

import type { Path } from "@nustackdev/ui-core";
import { type Anchor, send } from "../../space/ref";
import { readingOrder, withNewCell } from "../arrangement/layout/model";
import { type ArrangementKind, emitPlane } from "../base/ref";
import type { LayoutRow } from "../base/types";
import { MEMBERSHIP } from "../base/wire";

/** Where a new cell goes: after that cell, at the top when null. */
export type Place = { after: string | null };

/** One add: a cell from `spec` ("" for the starter) at `after`, answered under `token`. */
export type Add = { token: string; spec: string } & Place;

/** Where a SpaceRef create puts a cell at `after` among `order`: after it, else before the first. */
export function addAnchor(order: readonly string[], after: string | null): Anchor {
	if (after !== null) return { after };
	return order.length ? { before: order[0] } : {};
}

/**
 * Add a cell to plane `plane`, drawn at `path` and arranged as `arrangement`
 * (null for a plane that only runs), its cells laid out as `layout` now.
 */
export function addCell(
	path: Path,
	plane: string,
	arrangement: ArrangementKind | null,
	layout: readonly LayoutRow[],
	{ token, spec, after }: Add,
): void {
	const named = spec ? { spec } : {};
	if (arrangement === "layout") {
		emitPlane(path, MEMBERSHIP.add, { token, at: withNewCell(layout, token, after), ...named });
		return;
	}
	const anchor = addAnchor(readingOrder(layout), after);
	send("create", { token, parent: plane, kind: "cell", ...named, ...anchor });
}
