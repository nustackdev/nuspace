// The shared case table (./cases.json): what the server's reconcile
// (`nuspace/web/ops/layout/model.py`) makes of a wire layout, case by case.
// The server's tests run the same table, so `coerceLayout` and the server
// read any layout the same way: a list as body, areas in reading order, one
// seen set, the strip rules, leftovers last in body.

import { describe, expect, it } from "vitest";
import { coerceLayout } from "../types";
import raw from "./cases.json?raw";

type Case = { name: string; raw: unknown; cells: string[]; want: unknown };

const cases = JSON.parse(raw) as Case[];

describe("the shared reconcile cases", () => {
	it("has cases", () => {
		expect(cases.length).toBeGreaterThan(10);
	});

	it.each(cases.map((c) => [c.name, c] as const))("%s", (_, c) => {
		expect(
			coerceLayout(
				c.raw,
				c.cells.map((id) => ({ id })),
			),
		).toEqual(c.want);
	});
});
