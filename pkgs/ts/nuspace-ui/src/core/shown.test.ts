// What `planes.open` reports: main's planes in order with their params, then
// the floated planes main does not show, with theirs. Without floats it is
// main's list exactly, an empty one included.

import { describe, expect, it } from "vitest";
import { type FloatedPlane, shownPlanes } from "./shown";

describe("shownPlanes", () => {
	it("is main's planes in order with their params when nothing floats", () => {
		expect(shownPlanes(["a", "b"], { a: { q: "1" }, b: {} }, [])).toEqual({
			plane_ids: ["a", "b"],
			params: { a: { q: "1" }, b: {} },
		});
	});

	it("is empty when nothing is shown", () => {
		expect(shownPlanes([], {}, [])).toEqual({ plane_ids: [], params: {} });
	});

	it("gives a main plane without params empty ones", () => {
		expect(shownPlanes(["a"], {}, []).params).toEqual({ a: {} });
	});

	it("puts floated planes after main's, in float order, with their params", () => {
		const floats: FloatedPlane[] = [
			{ plane: "y", params: { tab: "2" } },
			{ plane: "x", params: {} },
		];
		expect(shownPlanes(["a"], { a: {} }, floats)).toEqual({
			plane_ids: ["a", "y", "x"],
			params: { a: {}, y: { tab: "2" }, x: {} },
		});
	});

	it("reports a plane main also shows once, where main has it, with main's params", () => {
		const floats = [{ plane: "a", params: { tab: "float" } }];
		expect(shownPlanes(["a", "b"], { a: { tab: "main" }, b: {} }, floats)).toEqual({
			plane_ids: ["a", "b"],
			params: { a: { tab: "main" }, b: {} },
		});
	});

	it("shows floats alone when main shows nothing", () => {
		expect(shownPlanes([], {}, [{ plane: "x", params: {} }])).toEqual({
			plane_ids: ["x"],
			params: { x: {} },
		});
	});
});
