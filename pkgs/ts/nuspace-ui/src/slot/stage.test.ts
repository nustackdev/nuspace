// A closed slot, settled on the route change: its node goes at once, its UI
// is taken down, a late frame from its run refused, and nothing of it is
// there when the slot opens again. A restarted slot shows the run it draws
// until the new one painted, then swaps: the old run goes and its late
// frames are refused.

import { OPS } from "@nustackdev/ui-core";
import { nodeAt, tree } from "@nustackdev/ui-kit";
import { describe, expect, it } from "vitest";
import { drawnRun, slotPath, uiPath } from "./address";
import { admits, settleSlots, swapRun } from "./stage";
import { applySlotOp } from "./state";

describe("a closed slot", () => {
	const shell = ["closed-ui", "shell"];
	const ui = [...uiPath(shell, "a", "r1", "c1"), "out"];
	const draw = (value: string) => ({ op: OPS.write, ref: ui, payload: { value } });
	const slot = (id: string) => [...slotPath(shell, id)].map((s) => [s, null] as [string, null]);

	it("goes at once, node and UI, stays gone through late frames, and reopens empty", () => {
		tree.write(slot("a"), { plane: "a" });
		tree.write(slot("b"), { plane: "b" });
		tree.dispatch(draw("old"));
		expect(nodeAt(ui)?.props.value).toBe("old");

		settleSlots(shell, ["b"]);
		expect(nodeAt(slotPath(shell, "a"))).toBeNull();
		expect(nodeAt(slotPath(shell, "b"))).not.toBeNull();
		expect(nodeAt(ui)).toBeNull();
		expect(admits(draw("late"))).toBe(false);
		const other = [...uiPath(shell, "b", "r1", "c1"), "out"];
		expect(admits({ op: OPS.write, ref: other, payload: null })).toBe(true);

		settleSlots(shell, ["a"]);
		expect(nodeAt(ui)).toBeNull();
		expect(admits(draw("fresh"))).toBe(true);
		expect(nodeAt(slotPath(shell, "b"))).toBeNull();
	});
});

describe("a restarted slot", () => {
	const shell = ["run-ui", "shell"];
	const at = slotPath(shell, "a");
	const frame = (run: string, value: string) => ({
		op: OPS.write,
		ref: [...uiPath(shell, "a", run, "c1"), "out"],
		payload: { value },
	});
	const setRun = (run: string) => {
		const props = { ...(nodeAt(at)?.props ?? {}) };
		applySlotOp(props, "set_run", { run });
		tree.setProps(at, props);
	};

	it("draws the first run at once, keeps it until the next paints, then lets it go", () => {
		tree.write(
			at.map((s) => [s, null] as [string, null]),
			{ plane: "a" },
		);
		setRun("r1");
		expect(drawnRun(shell, "a")).toBe("r1");
		tree.dispatch(frame("r1", "old"));
		setRun("r2");
		// Named, not painted: the old drawing stays what the slot shows.
		expect(drawnRun(shell, "a")).toBe("r1");
		tree.dispatch(frame("r2", "new"));
		swapRun(shell, "a", "r2");
		expect(drawnRun(shell, "a")).toBe("r2");
		expect(nodeAt(uiPath(shell, "a", "r1", "c1"))).toBeNull();
		expect(admits(frame("r1", "late"))).toBe(false);
		expect(admits(frame("r2", "more"))).toBe(true);
		settleSlots(shell, []);
	});

	it("keeps the early frames of a run not named yet through a swap", () => {
		settleSlots(shell, ["a"]);
		tree.write(
			at.map((s) => [s, null] as [string, null]),
			{ plane: "a" },
		);
		setRun("r1");
		tree.dispatch(frame("r1", "old"));
		setRun("r2");
		// Two quick restarts: r3 draws before the device names it.
		tree.dispatch(frame("r3", "early"));
		swapRun(shell, "a", "r2");
		expect(nodeAt(uiPath(shell, "a", "r1", "c1"))).toBeNull();
		expect(admits(frame("r1", "late"))).toBe(false);
		expect(nodeAt(uiPath(shell, "a", "r3", "c1"))).not.toBeNull();
		expect(admits(frame("r3", "more"))).toBe(true);
		setRun("r3");
		swapRun(shell, "a", "r3");
		expect(drawnRun(shell, "a")).toBe("r3");
		expect(nodeAt([...uiPath(shell, "a", "r3", "c1"), "out"])?.props.value).toBe("early");
		expect(nodeAt(uiPath(shell, "a", "r2", "c1"))).toBeNull();
		expect(admits(frame("r2", "late"))).toBe(false);
		settleSlots(shell, []);
	});

	it("swaps to none and takes every named run down", () => {
		settleSlots(shell, ["a"]);
		tree.write(
			at.map((s) => [s, null] as [string, null]),
			{ plane: "a" },
		);
		setRun("r1");
		tree.dispatch(frame("r1", "old"));
		setRun("");
		swapRun(shell, "a", "");
		expect(drawnRun(shell, "a")).toBe("");
		expect(nodeAt(uiPath(shell, "a", "r1", "c1"))).toBeNull();
		expect(admits(frame("r1", "late"))).toBe(false);
		settleSlots(shell, []);
	});
});
