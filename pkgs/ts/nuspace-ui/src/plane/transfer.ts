// Where a cell can be transferred to: another plane, picked from a list.
//
// The list is asked for when the cell's "Move to plane" picker opens (and as
// a cell drag starts, ./layout/drag.ts), and only then: SpaceRef `targets`
// (../space/ref.ts), answered once under its token with every live web
// plane that is not a system plane. Nothing keeps it live, and each open
// asks again.
//
// The plane leaves itself out: a transfer to the cell's own plane is
// refused (that is a reorder, `move`). A system plane as the source is
// refused by the op too, and the refusal toasts.
//
// A transfer is a SpaceRef `transfer` and nothing more: the cell leaves this
// plane when its prog paints it gone, and lands on the other's.

import { UNTITLED } from "../core/looks";

/** A plane a cell can go to, as the `targets` answer lists it. `""` for no title or icon. */
export type Target = { id: string; title: string; icon: string };

/** A wire target list, bare or as `{planes}`. Entries with no id are dropped. */
export function coerceTargets(raw: unknown): Target[] {
	if (raw && typeof raw === "object" && !Array.isArray(raw))
		raw = (raw as Record<string, unknown>).planes;
	if (!Array.isArray(raw)) return [];
	const out: Target[] = [];
	for (const e of raw) {
		if (!e || typeof e !== "object") continue;
		const r = e as Record<string, unknown>;
		const id = typeof r.id === "string" ? r.id : "";
		if (!id) continue;
		const text = (k: string) => (typeof r[k] === "string" ? (r[k] as string) : "");
		out.push({ id, title: text("title"), icon: text("icon") });
	}
	return out;
}

/** Where a cell of plane `planeId` can go: every other target, by title, "Untitled" for none. */
export function targetsFrom(targets: readonly Target[], planeId: string): Target[] {
	return targets
		.filter((t) => t.id !== planeId)
		.map((t) => ({ ...t, title: t.title || UNTITLED }))
		.sort((a, b) => a.title.localeCompare(b.title) || a.id.localeCompare(b.id));
}
