// The PlaneRef's props, narrowed by category (protocol v2): View settings
// fall back to doc, full and a kept gutter; switches are off until the prog
// turns them on; a Layout's ids are read off its rows; and what the browser
// offers follows from the switches and their combinations (`canOf`).

import { describe, expect, it } from "vitest";
import { canOf, coercePlane, readable } from "./ref";
import { ARRANGEMENT, MEMBERSHIP, PROTOCOL, VIEW, VIEWPORT } from "./wire";

describe("coercePlane", () => {
	it("reads the widths it knows and falls back to doc", () => {
		for (const w of ["doc", "board", "full"])
			expect(coercePlane({ [VIEW.width]: w }).view.width).toBe(w);
		expect(coercePlane({ [VIEW.width]: "page" }).view.width).toBe("doc");
		expect(coercePlane({}).view.width).toBe("doc");
	});

	it("is full framed with its gutter by default, every switch off", () => {
		const p = coercePlane({});
		expect(p.view).toEqual({ width: "doc", frame: "full", gutter: true });
		expect(p.arrangement.kind).toBeNull();
		expect(p.arrangement.enabled).toBe(false);
		expect(p.membership).toEqual({ add: false, remove: false });
		expect(p.viewport).toEqual({ scroll: false, screen: false });
		expect(coercePlane({ [VIEW.frame]: "bare", [VIEW.gutter]: false }).view).toMatchObject({
			frame: "bare",
			gutter: false,
		});
	});

	it("reads each switch by its whole wire name", () => {
		const p = coercePlane({
			[ARRANGEMENT.kind]: "list",
			[ARRANGEMENT.enabled]: true,
			[MEMBERSHIP.addEnabled]: true,
			[MEMBERSHIP.removeEnabled]: true,
			[VIEWPORT.scrollEnabled]: true,
			[VIEWPORT.screenEnabled]: true,
		});
		expect(p.arrangement.kind).toBe("list");
		expect(p.arrangement.enabled).toBe(true);
		expect(p.membership).toEqual({ add: true, remove: true });
		expect(p.viewport).toEqual({ scroll: true, screen: true });
		expect(coercePlane({ [ARRANGEMENT.kind]: "zones" }).arrangement.kind).toBeNull();
	});

	it("reads a Layout's ids off its rows, in reading order", () => {
		const p = coercePlane({
			[ARRANGEMENT.kind]: "layout",
			[ARRANGEMENT.rows]: [
				{
					kind: "strip",
					columns: [
						{ cells: ["b", "c"], share: 0.5 },
						{ cells: ["a"], share: 0.5 },
					],
				},
				{ kind: "cell", cell: "d" },
			],
		});
		expect(p.arrangement.cells).toEqual(["b", "c", "a", "d"]);
		expect(p.arrangement.rows).toHaveLength(2);
	});

	it("draws a List one row per id, in core order, whatever rows say", () => {
		const p = coercePlane({
			[ARRANGEMENT.kind]: "list",
			[ARRANGEMENT.cells]: ["b", "a"],
			[ARRANGEMENT.rows]: [{ kind: "cell", cell: "a" }],
		});
		expect(p.arrangement.cells).toEqual(["b", "a"]);
		expect(p.arrangement.rows).toEqual([
			{ kind: "cell", cell: "b" },
			{ kind: "cell", cell: "a" },
		]);
	});
});

describe("canOf, the combinations", () => {
	const can = (kind: string | null, enabled: boolean, add: boolean, remove: boolean) =>
		canOf(
			coercePlane({
				[ARRANGEMENT.kind]: kind,
				[ARRANGEMENT.enabled]: enabled,
				[MEMBERSHIP.addEnabled]: add,
				[MEMBERSHIP.removeEnabled]: remove,
			}),
		);

	it("offers everything with every switch on, sides for a Layout only", () => {
		expect(can("layout", true, true, true)).toEqual({
			arrange: true,
			sides: true,
			append: true,
			insert: true,
			remove: true,
		});
		expect(can("list", true, true, true).sides).toBe(false);
	});

	it("adds only at the end with the arrangement off", () => {
		expect(can("list", false, true, true)).toEqual({
			arrange: false,
			sides: false,
			append: true,
			insert: false,
			remove: true,
		});
	});

	it("offers no add with add off, no delete with remove off", () => {
		expect(can("layout", true, false, true)).toMatchObject({ append: false, insert: false });
		expect(can("layout", true, true, false).remove).toBe(false);
	});

	it("offers nothing without an arrangement: membership needs one", () => {
		expect(can(null, true, true, true)).toEqual({
			arrange: false,
			sides: false,
			append: false,
			insert: false,
			remove: false,
		});
	});
});

describe("the protocol", () => {
	it("reads major 2, and a prog that has not said yet", () => {
		expect(PROTOCOL).toBe(2);
		expect(readable(2)).toBe(true);
		expect(readable(2.3)).toBe(true);
		expect(readable(null)).toBe(true);
		expect(readable(1)).toBe(false);
		expect(readable(3)).toBe(false);
	});
});
