// The PlaneRef's props, narrowed: the width doc, board or full and anything
// else (the old `page` among them) read as doc; caps this build does not
// know dropped; a Layout's ids read off its rows in reading order, a List's
// as painted; and which protocol majors this build reads.

import { describe, expect, it } from "vitest";
import { coercePlane, readable } from "./ref";

describe("plane width on the wire", () => {
	it("reads doc, board and full as they are, and anything unknown as doc", () => {
		expect(coercePlane({ width: "doc" }).width).toBe("doc");
		expect(coercePlane({ width: "board" }).width).toBe("board");
		expect(coercePlane({ width: "full" }).width).toBe("full");
		expect(coercePlane({ width: "page" }).width).toBe("doc");
		expect(coercePlane({}).width).toBe("doc");
	});
});

describe("the PlaneRef's props", () => {
	it("keeps only the caps it knows, locked and full by default", () => {
		const p = coercePlane({ caps: ["list", "zones", "edit"] });
		expect([...p.caps]).toEqual(["list", "edit"]);
		expect(p.editable).toBe(false);
		expect(p.frame).toBe("full");
		expect(coercePlane({ frame: "bare" }).frame).toBe("bare");
	});

	it("reads a Layout's ids off its rows, in reading order", () => {
		const p = coercePlane({
			caps: ["layout"],
			layout: [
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
		expect(p.cells).toEqual(["b", "c", "a", "d"]);
		expect(p.layout).toHaveLength(2);
	});

	it("draws a List one row per id, in core order", () => {
		const p = coercePlane({
			caps: ["list"],
			cells: ["b", "a"],
			layout: [{ kind: "cell", cell: "a" }],
		});
		expect(p.cells).toEqual(["b", "a"]);
		expect(p.layout).toEqual([
			{ kind: "cell", cell: "b" },
			{ kind: "cell", cell: "a" },
		]);
	});
});

describe("the protocol", () => {
	it("reads major 1, and a prog that has not said yet", () => {
		expect(readable(1)).toBe(true);
		expect(readable(1.2)).toBe(true);
		expect(readable(null)).toBe(true);
		expect(readable(2)).toBe(false);
		expect(readable(0)).toBe(false);
	});
});
