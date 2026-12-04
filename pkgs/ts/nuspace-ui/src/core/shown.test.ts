// What `planes.open` reports: the stage's planes in order with their params, then
// the planes in the tray the stage does not show, with theirs. Without trays it is
// the stage's list exactly, an empty one included.

import { describe, expect, it } from "vitest";
import { shownPlanes, type TrayPlane } from "./shown";

describe("shownPlanes", () => {
	it("is the stage's planes in order with their params when nothing moves", () => {
		expect(shownPlanes(["a", "b"], { a: { q: "1" }, b: {} }, [])).toEqual({
			plane_ids: ["a", "b"],
			params: { a: { q: "1" }, b: {} },
		});
	});

	it("is empty when nothing is shown", () => {
		expect(shownPlanes([], {}, [])).toEqual({ plane_ids: [], params: {} });
	});

	it("gives a stage plane without params empty ones", () => {
		expect(shownPlanes(["a"], {}, []).params).toEqual({ a: {} });
	});

	it("puts planes in the tray after the stage's, in tray order, with their params", () => {
		const trays: TrayPlane[] = [
			{ plane: "y", params: { tab: "2" } },
			{ plane: "x", params: {} },
		];
		expect(shownPlanes(["a"], { a: {} }, trays)).toEqual({
			plane_ids: ["a", "y", "x"],
			params: { a: {}, y: { tab: "2" }, x: {} },
		});
	});

	it("reports a plane the stage also shows once, where the stage has it, with the stage's params", () => {
		const trays = [{ plane: "a", params: { tab: "tray" } }];
		expect(shownPlanes(["a", "b"], { a: { tab: "main" }, b: {} }, trays)).toEqual({
			plane_ids: ["a", "b"],
			params: { a: { tab: "main" }, b: {} },
		});
	});

	it("shows trays alone when the stage shows nothing", () => {
		expect(shownPlanes([], {}, [{ plane: "x", params: {} }])).toEqual({
			plane_ids: ["x"],
			params: { x: {} },
		});
	});
});
