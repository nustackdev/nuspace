// The dock's decisions, as plain functions: which of its buttons is lit for
// what the screen shows. The dock (./Dock.tsx) only draws them.

import type { Role, Roles } from "../../core/desks";
import type { Route } from "../../core/router";

/** One of the dock's buttons: the sidebar's, or a role's plane. */
export type Tab = "sidebar" | Role;

/**
 * The button lit: the sidebar's while the sidebar screen is open, else the
 * role whose plane the screen shows solo, else none (another plane, a desk,
 * a page not found, the roles not landed yet).
 */
export function activeTab(route: Route, roles: Roles | null, sidebar: boolean): Tab | null {
	if (sidebar) return "sidebar";
	if (route.kind !== "solo" || !roles) return null;
	for (const role of Object.keys(roles) as Role[]) {
		if (roles[role] && roles[role] === route.plane) return role;
	}
	return null;
}
