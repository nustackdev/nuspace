// What `planes.open` reports: the stage's planes in order as panes with their
// params, then the planes in the tray the stage does not show, with theirs. Without
// trays it is the stage's list exactly, an empty one included. A stage pane's id
// is its plane's (../pane/id.ts); a tray brings its own, so a plane opened again
// in the tray is a second pane.

import { describe, expect, it } from "vitest";
import { shownPlanes, type TrayPlane } from "./shown";

describe("shownPlanes", () => {
	it("is the stage's planes in order with their params when nothing moves", () => {
		expect(shownPlanes(["a", "b"], { a: { q: "1" }, b: {} }, [])).toEqual({
			pane_ids: ["a", "b"],
			planes: { a: "a", b: "b" },
			params: { a: { q: "1" }, b: {} },
		});
	});

	it("is empty when nothing is shown", () => {
		expect(shownPlanes([], {}, [])).toEqual({ pane_ids: [], planes: {}, params: {} });
	});

	it("gives a stage plane without params empty ones", () => {
		expect(shownPlanes(["a"], {}, []).params).toEqual({ a: {} });
	});

	it("puts planes in the tray after the stage's, in tray order, with their params", () => {
		const trays: TrayPlane[] = [
			{ pane: "y", plane: "y", params: { tab: "2" } },
			{ pane: "x", plane: "x", params: {} },
		];
		expect(shownPlanes(["a"], { a: {} }, trays)).toEqual({
			pane_ids: ["a", "y", "x"],
			planes: { a: "a", y: "y", x: "x" },
			params: { a: {}, y: { tab: "2" }, x: {} },
		});
	});

	it("reports a plane the stage also shows once, where the stage has it, with the stage's params", () => {
		const trays = [{ pane: "a", plane: "a", params: { tab: "tray" } }];
		expect(shownPlanes(["a", "b"], { a: { tab: "main" }, b: {} }, trays)).toEqual({
			pane_ids: ["a", "b"],
			planes: { a: "a", b: "b" },
			params: { a: { tab: "main" }, b: {} },
		});
	});

	it("shows trays alone when the stage shows nothing", () => {
		expect(shownPlanes([], {}, [{ pane: "x", plane: "x", params: {} }])).toEqual({
			pane_ids: ["x"],
			planes: { x: "x" },
			params: { x: {} },
		});
	});

	it("shows a plane opened again in the tray as a second pane, with its own params", () => {
		const trays: TrayPlane[] = [
			{ pane: "a", plane: "a", params: {} },
			{ pane: "a_k2x9", plane: "a", params: { tab: "2" } },
		];
		expect(shownPlanes(["a"], { a: { tab: "1" } }, trays)).toEqual({
			pane_ids: ["a", "a_k2x9"],
			planes: { a: "a", a_k2x9: "a" },
			params: { a: { tab: "1" }, a_k2x9: { tab: "2" } },
		});
	});
});
