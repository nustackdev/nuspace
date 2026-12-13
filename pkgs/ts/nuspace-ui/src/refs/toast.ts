// ToastRef: where the server tells this tab something went wrong. Mirrors
// `nuspace/web/refs/toast.py` `ToastRef`.
//
// It draws nothing of its own. A `show` write is one failed interaction (a
// click, an edit, a move the server refused), its error's type as the title
// and its message under it, shown in the kit's toaster, which the shell
// mounts once (../shell/Shell.tsx). A `created` write answers a create sent
// with a token: it goes to what waits on that token (../space/create.ts).
//
// The other way: a delete toasts here in the browser, with an Undo that is
// SpaceRef's `restore` (../space/ref.ts). The space node lives as long as the
// tab, so the Undo still lands after the slot that deleted has gone. The
// server restores the plane, or the cells, which come back where they were.

import { type NodeEntry, toast } from "@nustackdev/ui-kit";
import { created } from "../space/create";
import { restoreNodes } from "../space/ref";

/** Show one `show` payload as a toast, or hand a `created` one on. Testable. */
export function applyToastWrite(payload: unknown): void {
	const p = (payload ?? {}) as Record<string, unknown>;
	const op = String(p.op ?? "");
	if (op === "created") {
		created(String(p.token ?? ""), String(p.id ?? ""), String(p.name ?? ""));
		return;
	}
	if (op !== "show") return;
	toast({ tone: "danger", title: String(p.type ?? "Error"), description: String(p.message ?? "") });
}

/** Toast a plane's delete, with an Undo that brings it back with all under it. */
export function deletedPlane(id: string, parent: string, title: string): void {
	toast({
		title: "Plane deleted",
		description: title,
		action: { label: "Undo", onClick: () => restoreNodes([id], parent) },
	});
}

/** Toast a delete of one cell or several of `parent`, with an Undo that brings them all back. */
export function deletedCells(ids: string[], parent: string): void {
	if (ids.length === 0) return;
	toast({
		title: ids.length === 1 ? "Cell deleted" : `${ids.length} cells deleted`,
		action: { label: "Undo", onClick: () => restoreNodes([...ids], parent) },
	});
}

export const ToastRef: NodeEntry = {
	component: () => null,
	handlers: { write: (_ctx, payload) => applyToastWrite(payload) },
};
