// The phone face's decisions, as plain functions: what the add menu lists.
// The face (./PhonePlane.tsx) and its menus only draw them. Where an added
// cell goes is the arrangement's (../writes.ts).

import { slashPackages } from "../input/slash";
import type { CellSpec } from "../types";

/** One block of the + menu: a package's title (none for the top rows), then its sections. */
export type AddGroup = {
	title: string | null;
	sections: { heading: string | null; items: CellSpec[] }[];
};

/**
 * What the + menu lists: the desktop `/` menu's rows with nothing typed
 * (../input/slash.ts), the empty program and nuverse's on top, every
 * other package under its title. All open: a phone scrolls, it does not fold.
 */
export function addCellGroups(cellSpecs: CellSpec[]): AddGroup[] {
	return slashPackages("", cellSpecs).map((pkg) => ({
		title: pkg.key === null ? null : pkg.label,
		sections: pkg.sections,
	}));
}
