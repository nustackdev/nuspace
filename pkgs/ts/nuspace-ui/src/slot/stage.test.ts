// A closed slot, settled on the route change: its node goes at once, its UI
// is taken down, a late frame from its run refused, and nothing of it is
// there when the slot opens again.

import { OPS } from "@nustackdev/ui-core";
import { nodeAt, tree } from "@nustackdev/ui-kit";
import { describe, expect, it } from "vitest";
import { slotPath, uiPath } from "./address";
import { admits, settleSlots } from "./stage";

describe("a closed slot", () => {
	const shell = ["closed-ui", "shell"];
	const ui = [...uiPath(shell, "a", "c1"), "out"];
	const draw = (value: string) => ({ op: OPS.write, ref: ui, payload: { value } });
	const slot = (id: string) => [...slotPath(shell, id)].map((s) => [s, null] as [string, null]);

	it("goes at once, node and UI, stays gone through late frames, and reopens empty", () => {
		tree.getState().write(slot("a"), { plane: "a" });
		tree.getState().write(slot("b"), { plane: "b" });
		tree.getState().dispatch(draw("old"));
		expect(nodeAt(ui)?.props.value).toBe("old");

		settleSlots(shell, ["b"]);
		expect(nodeAt(slotPath(shell, "a"))).toBeNull();
		expect(nodeAt(slotPath(shell, "b"))).not.toBeNull();
		expect(nodeAt(ui)).toBeNull();
		expect(admits(draw("late"))).toBe(false);
		const other = [...uiPath(shell, "b", "c1"), "out"];
		expect(admits({ op: OPS.write, ref: other, payload: null })).toBe(true);

		settleSlots(shell, ["a"]);
		expect(nodeAt(ui)).toBeNull();
		expect(admits(draw("fresh"))).toBe(true);
		expect(nodeAt(slotPath(shell, "b"))).toBeNull();
	});
});
