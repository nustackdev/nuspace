// The plane screen's decisions, as plain functions: where an added cell
// goes, what the add menu lists. The screen (./MobilePlane.tsx) and its menus
// only draw them.

import { createToken, onCreated } from "../../plane/create";
import { slashPackages } from "../../plane/input/slash";
import type { Notify } from "../../plane/ops";
import type { CellSpec, LayoutRow } from "../../plane/types";

/**
 * The layout with `cell` added at the end of the plane: after the last cell
 * in reading order, a row of its own. Under a strip it is its own row too,
 * never tucked into the strip's last column.
 */
export function appendRows(layout: readonly LayoutRow[], cell: string): LayoutRow[] {
	return [...layout, { kind: "cell", cell }];
}

/**
 * Add a cell made from the Cell named `spec` at the end of the plane, "" for
 * the empty program. `then` gets its id once the server made it
 * (../../plane/create.ts).
 */
export function appendCell(
	notify: Notify,
	layout: readonly LayoutRow[],
	spec: string,
	then: (id: string) => void = () => {},
): void {
	const token = createToken();
	onCreated(token, then);
	notify("cell.create", { token, name: spec, rows: appendRows(layout, token) });
}

/** One block of the + menu: a package's title (none for the top rows), then its sections. */
export type AddGroup = {
	title: string | null;
	sections: { heading: string | null; items: CellSpec[] }[];
};

/**
 * What the + menu lists: the desktop `/` menu's rows with nothing typed
 * (../../plane/input/slash.ts), the empty program and nuverse's on top, every
 * other package under its title. All open: a phone scrolls, it does not fold.
 */
export function addCellGroups(cellSpecs: CellSpec[]): AddGroup[] {
	return slashPackages("", cellSpecs).map((pkg) => ({
		title: pkg.key === null ? null : pkg.label,
		sections: pkg.sections,
	}));
}
