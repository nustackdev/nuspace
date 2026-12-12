// The plane screen's decisions, as plain functions: what a cell's options
// and the plane's ⋯ sheet offer, where an added cell goes, what the add sheet
// lists. The screen (./MobilePlane.tsx)
// and its sheets only draw them.

import { createToken, onCreated } from "../../plane/create";
import { slashPackages } from "../../plane/input/slash";
import type { Notify } from "../../plane/ops";
import type { CellSpec, Layout } from "../../plane/types";

/** What a cell's options sheet offers, in sheet order. */
export type CellAction = "restart" | "copy" | "source" | "move" | "delete";

/**
 * The actions on a cell: restart, copy its id and view its source on every
 * plane; "Move to" another area of the layout and delete only where the
 * plane can be written, as on desktop's menu.
 */
export function cellActions(editable: boolean): CellAction[] {
	return editable ? ["restart", "copy", "source", "move", "delete"] : ["restart", "copy", "source"];
}

/** What a plane's ⋯ sheet offers, in sheet order. */
export type PlaneInfoAction = "restart" | "delete" | "rename" | "icon" | "inside" | "edit";

/**
 * The actions on the plane on screen, in desktop's pane menu order: the
 * actions (Restart, Delete), then the edits (Rename, Change icon, Add plane
 * inside), Edit cells last among them. Every plane can take a restart, a new
 * title and icon, a child; one with cells can have them edited (a plane that
 * cannot be written still has options per cell: restart, copy, source); a
 * system plane cannot be deleted. One the inspector draws (`inspected`)
 * runs nothing and its cells are read-only: no restart, no Edit cells.
 */
export function planeInfoActions(
	system: boolean,
	hasCells = false,
	inspected = false,
): PlaneInfoAction[] {
	const out: PlaneInfoAction[] = [];
	if (!inspected) out.push("restart");
	if (!system) out.push("delete");
	out.push("rename", "icon", "inside");
	if (hasCells && !inspected) out.push("edit");
	return out;
}

/** The group of a ⋯ sheet action, as desktop's menu groups it: a separator between two. */
export function planeInfoGroup(action: PlaneInfoAction): "actions" | "edits" {
	return action === "restart" || action === "delete" ? "actions" : "edits";
}

/**
 * The layout with `cell` added at the end of the plane: after the last cell
 * in reading order, a row of its own. Under a strip it is its own row too,
 * never tucked into the strip's last column.
 */
export function appendRows(layout: Layout, cell: string): Layout {
	return { ...layout, body: [...layout.body, { kind: "cell", cell }] };
}

/**
 * Add a cell made from the Cell named `spec` at the end of the plane, "" for
 * the empty program. `then` gets its id once the server made it
 * (../../plane/create.ts).
 */
export function appendCell(
	notify: Notify,
	layout: Layout,
	spec: string,
	then: (id: string) => void = () => {},
): void {
	const token = createToken();
	onCreated(token, then);
	notify("cell.create", { token, name: spec, layout: appendRows(layout, token) });
}

/** One block of the + sheet: a package's title (none for the top rows), then its sections. */
export type AddGroup = {
	title: string | null;
	sections: { heading: string | null; items: CellSpec[] }[];
};

/**
 * What the + sheet lists: the desktop `/` menu's rows with nothing typed
 * (../../plane/input/slash.ts), the empty program and nuverse's on top, every
 * other package under its title. All open: a phone scrolls, it does not fold.
 */
export function addCellGroups(cellSpecs: CellSpec[]): AddGroup[] {
	return slashPackages("", cellSpecs).map((pkg) => ({
		title: pkg.key === null ? null : pkg.label,
		sections: pkg.sections,
	}));
}
