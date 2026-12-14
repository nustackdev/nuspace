// Test helper: the desks shipped as the server ships them, by change.

import type { Path } from "@nustackdev/ui-core";
import { applyDesksWrite } from "./desks";

/** The desk ids shipped so far, so a ship that leaves one out drops it. */
const shipped = new Set<string>();

/**
 * Ship `desks` whole, in `order` (their keys' order when left out), as the
 * desks' follower would: each desk `set_desk`, each left out `drop_desk`,
 * the order `desks.clear` then one `desks.insert`. A desk that does not read
 * is shipped all the same, as a server would.
 */
export function shipDesks(
	at: Path | null,
	desks: Record<string, unknown>,
	order: string[] = Object.keys(desks),
): void {
	for (const id of shipped) {
		if (Object.hasOwn(desks, id)) continue;
		applyDesksWrite(at, { op: "drop_desk", desk_id: id });
		shipped.delete(id);
	}
	for (const [id, desk] of Object.entries(desks)) {
		applyDesksWrite(at, { op: "set_desk", desk_id: id, desk });
		shipped.add(id);
	}
	applyDesksWrite(at, { op: "desks.clear" });
	applyDesksWrite(at, { op: "desks.insert", ids: order, after: "" });
}
