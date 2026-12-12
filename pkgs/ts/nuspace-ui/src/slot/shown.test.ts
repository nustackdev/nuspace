// What `slots.open` reports: the stage's planes in order as slots with their
// params, then the planes in the tray the stage does not show, with theirs,
// each with its viewer override. Without trays it is the stage's list
// exactly, an empty one included. A slot's id is its plane's (./id.ts).

import { describe, expect, it } from "vitest";
import { shownSlots, type TrayPlane } from "./shown";

const rec = (slot: string, params = {}, viewer = "") => ({ slot, plane: slot, params, viewer });

describe("shownSlots", () => {
	it("is the stage's planes in order with their params when nothing moves", () => {
		expect(shownSlots(["a", "b"], { a: { q: "1" }, b: {} }, [])).toEqual([
			rec("a", { q: "1" }),
			rec("b"),
		]);
	});

	it("is empty when nothing is shown", () => {
		expect(shownSlots([], {}, [])).toEqual([]);
	});

	it("gives a stage plane without params empty ones", () => {
		expect(shownSlots(["a"], {}, [])[0].params).toEqual({});
	});

	it("puts planes in the tray after the stage's, in tray order, with their params", () => {
		const trays: TrayPlane[] = [
			{ slot: "y", plane: "y", params: { tab: "2" } },
			{ slot: "x", plane: "x", params: {} },
		];
		expect(shownSlots(["a"], { a: {} }, trays)).toEqual([
			rec("a"),
			rec("y", { tab: "2" }),
			rec("x"),
		]);
	});

	it("reports a plane the stage also shows once, where the stage has it, with the stage's params", () => {
		const trays = [{ slot: "a", plane: "a", params: { tab: "tray" } }];
		expect(shownSlots(["a", "b"], { a: { tab: "main" }, b: {} }, trays)).toEqual([
			rec("a", { tab: "main" }),
			rec("b"),
		]);
	});

	it("shows trays alone when the stage shows nothing", () => {
		expect(shownSlots([], {}, [{ slot: "x", plane: "x", params: {} }])).toEqual([rec("x")]);
	});

	it("carries each slot's viewer override, the rule's empty one for the rest", () => {
		expect(shownSlots(["a", "b"], {}, [], { b: "explorer" })).toEqual([
			rec("a"),
			rec("b", {}, "explorer"),
		]);
	});
});
