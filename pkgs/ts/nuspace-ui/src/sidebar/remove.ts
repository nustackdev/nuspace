// Deleting a Plane from a sidebar row: the same SpaceRef `remove` a slot's
// header sends (../space/ref.ts).
//
// The server refuses a system Plane's delete, so the row offers none. No
// confirm: the delete toasts an Undo instead (../refs/toast.ts).
//
// Nothing here moves the tab off what went: the tree holds only open
// branches, so it cannot say what was under the Plane. Each open slot on a
// Plane that went is told so and leaves by itself.

import { deletedPlane } from "../refs/toast";
import { removeNodes } from "../space/ref";
import type { PlaneTree } from "./types";

/** Whether to offer a delete: a Plane the tree holds and that is not a system one. */
export function canDelete(tree: PlaneTree, id: string): boolean {
	const row = tree[id];
	return !!row && !row.system;
}

/** Delete `id` (a child of `parent`) and everything under it, and toast an Undo. */
export function deletePlane(id: string, parent: string, title: string): void {
	removeNodes([id], parent);
	deletedPlane(id, parent, title);
}
