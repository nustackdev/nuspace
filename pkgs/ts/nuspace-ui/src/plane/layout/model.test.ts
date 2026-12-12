// The layout model: reading order, and above all the rows a drop, a key, a
// resize or a create sends. Given a drag source and a drop spot, which op
// goes out with which rows, or none.

import { describe, expect, it } from "vitest";
import { AREAS, type Area, coerceLayout, emptyLayout, type Layout, type LayoutRow } from "../types";
import {
	areaOf,
	dropOp,
	inReadingOrder,
	linesAbove,
	movedTo,
	placed,
	plainLayout,
	readingOrder,
	resized,
	rowKey,
	rowsInOrder,
	type Source,
	type Spot,
	sameCells,
	seatOf,
	sharesOf,
	stepRows,
	withColumn,
	withNewCell,
	withoutCell,
} from "./model";

const P = "p_one";
const Q = "p_two";

const third = 1 / 3;

const one = (cell: string): LayoutRow => ({ kind: "cell", cell });
const strip = (...columns: [string[], number][]): LayoutRow => ({
	kind: "strip",
	columns: columns.map(([cells, share]) => ({ cells, share })),
});

/** A layout with `rows` in body and `rest` in the other areas. */
const body = (...rows: LayoutRow[]): Layout => ({ ...emptyLayout(), body: rows });

// p_one, body:  a  |  strip [b, c] [d]  |  e
const L = body(one("a"), strip([["b", "c"], 0.5], [["d"], 0.5]), one("e"));

// p_two, body:  x  |  strip [y] [z]
const LQ = body(one("x"), strip([["y"], 0.5], [["z"], 0.5]));

const cell = (c: string, plane = P): Source => ({ kind: "cell", plane, cell: c });
const gap = (index: number, plane = P, area: Area = "body"): Spot => ({
	kind: "gap",
	plane,
	area,
	index,
});
const side = (c: string, s: "left" | "right", plane = P, area: Area = "body"): Spot => ({
	kind: "side",
	plane,
	area,
	cell: c,
	side: s,
});
const column = (row: string, k: number, index: number, plane = P, area: Area = "body"): Spot => ({
	kind: "column",
	plane,
	area,
	row,
	column: k,
	index,
});
const end = (plane: string): Spot => ({ kind: "end", plane });

/** A drop within p_one, or from p_one onto p_two. */
const drop = (source: Source, spot: Spot) => dropOp(source, spot, L, spot.plane === Q ? LQ : L);

/** What the eye sees of one area (body by default): a cell row as its cell, a strip as its columns' cells. */
const shown = (layout: Layout | null | undefined, area: Area = "body") =>
	layout?.[area].map((r) => (r.kind === "cell" ? r.cell : r.columns.map((c) => c.cells))) ?? null;

/** The shares of the strip at `at` in body. */
const sharesAt = (layout: Layout | null | undefined, at: number) => {
	const r = layout?.body[at];
	return r?.kind === "strip" ? r.columns.map((c) => c.share) : null;
};

/** The layout a drop's `layout.set` carries. */
function setRows(got: ReturnType<typeof drop>): Layout {
	expect(got?.op).toBe("layout.set");
	return (got?.args as { layout: Layout } | undefined)?.layout ?? emptyLayout();
}

describe("reading order", () => {
	it("is row by row, a strip column by column", () => {
		expect(readingOrder(L)).toEqual(["a", "b", "c", "d", "e"]);
	});

	it("sorts the cells as drawn, a cell no row holds last", () => {
		const cells = ["e", "z", "d", "c", "b", "a"].map((id) => ({ id }));
		expect(inReadingOrder(cells, L).map((c) => c.id)).toEqual(["a", "b", "c", "d", "e", "z"]);
	});

	it("names a row by its first cell", () => {
		expect(L.body.map(rowKey)).toEqual(["a", "b", "e"]);
	});
});

describe("a line above a cell", () => {
	it("opens after the cell drawn above it, the top of the plane for the first", () => {
		const above = linesAbove(body(one("x"), ...L.body));
		expect(above.get("x")).toBeNull();
		expect(above.get("a")).toBe("x");
		expect(above.get("c")).toBe("b");
	});

	it("has no place under a strip or atop a strip's column", () => {
		const above = linesAbove(L);
		expect(["b", "d", "e"].map((c) => above.has(c))).toEqual([false, false, false]);
	});
});

describe("the wire layout", () => {
	const cells = ["a", "b", "c"].map((id) => ({ id }));

	it("is one row per cell when none is shipped", () => {
		expect(coerceLayout(undefined, cells)).toEqual(body(one("a"), one("b"), one("c")));
	});

	it("keeps to the cells: a strip left with one reads as a cell row, an unheld cell goes last", () => {
		const raw = [
			{
				kind: "strip",
				columns: [
					{ cells: ["a", "gone"], share: 0.5 },
					{ cells: ["gone2"], share: 0.5 },
				],
			},
			{ kind: "cell", cell: "a" },
			{ kind: "cell", cell: "b" },
		];
		expect(coerceLayout(raw, cells)).toEqual(body(one("a"), one("b"), one("c")));
	});

	it("rescales the shares of the columns left", () => {
		const raw = [
			{
				kind: "strip",
				columns: [
					{ cells: ["a"], share: 0.25 },
					{ cells: ["gone"], share: 0.5 },
					{ cells: ["b"], share: 0.25 },
				],
			},
		];
		expect(sharesAt(coerceLayout(raw, cells), 0)).toEqual([0.5, 0.5]);
	});
});

describe("strip rules", () => {
	it("takes a cell out: an empty column goes, the rest rescale", () => {
		const out = withoutCell(
			[
				{ cells: ["b", "c"], share: 0.25 },
				{ cells: ["d"], share: 0.75 },
			],
			"d",
		);
		expect(out).toEqual([{ cells: ["b", "c"], share: 1 }]);
	});

	it("gives a new column 1 / n, the rest giving it up in proportion", () => {
		const out = withColumn([{ cells: ["b"], share: 1 }], 0, ["a"]);
		expect(out).toEqual([
			{ cells: ["a"], share: 0.5 },
			{ cells: ["b"], share: 0.5 },
		]);
	});

	it("turns sizes into shares summing to 1", () => {
		const shares = sharesOf([33.3333, 66.6667]);
		expect(shares[0] + shares[1]).toBe(1);
		expect(shares[0]).toBeCloseTo(third);
	});
});

describe("drop: a cell alone, within its plane", () => {
	it("moves its row to a gap", () => {
		expect(shown(setRows(drop(cell("a"), gap(2))))).toEqual([[["b", "c"], ["d"]], "a", "e"]);
		expect(shown(setRows(drop(cell("e"), gap(0))))).toEqual(["e", "a", [["b", "c"], ["d"]]]);
		expect(shown(setRows(drop(cell("a"), gap(3))))).toEqual([[["b", "c"], ["d"]], "e", "a"]);
	});

	it("sends nothing for the gaps either side of itself", () => {
		expect(drop(cell("a"), gap(0))).toBeNull();
		expect(drop(cell("a"), gap(1))).toBeNull();
		expect(drop(cell("e"), gap(2))).toBeNull();
		expect(drop(cell("e"), gap(3))).toBeNull();
	});

	it("beside a cell alone, makes a strip of the two in that row's place", () => {
		const right = setRows(drop(cell("a"), side("e", "right")));
		expect(shown(right)).toEqual([
			[["b", "c"], ["d"]],
			[["e"], ["a"]],
		]);
		expect(sharesAt(right, 1)).toEqual([0.5, 0.5]);
		expect(shown(setRows(drop(cell("a"), side("e", "left"))))).toEqual([
			[["b", "c"], ["d"]],
			[["a"], ["e"]],
		]);
	});

	it("beside itself, sends nothing", () => {
		expect(drop(cell("a"), side("a", "left"))).toBeNull();
		expect(drop(cell("a"), side("a", "right"))).toBeNull();
	});

	it("beside a cell in a strip, adds a column on that side of its column", () => {
		const left = setRows(drop(cell("e"), side("d", "left")));
		expect(shown(left)).toEqual(["a", [["b", "c"], ["e"], ["d"]]]);
		for (const s of sharesAt(left, 1) ?? []) expect(s).toBeCloseTo(third);
		expect(shown(setRows(drop(cell("e"), side("b", "left"))))).toEqual([
			"a",
			[["e"], ["b", "c"], ["d"]],
		]);
		expect(shown(setRows(drop(cell("a"), side("d", "right"))))).toEqual([
			[["b", "c"], ["d"], ["a"]],
			"e",
		]);
	});

	it("into a strip's column, at the index as drawn", () => {
		expect(shown(setRows(drop(cell("a"), column("b", 1, 1))))).toEqual([
			[
				["b", "c"],
				["d", "a"],
			],
			"e",
		]);
		expect(shown(setRows(drop(cell("e"), column("b", 0, 0))))).toEqual([
			"a",
			[["e", "b", "c"], ["d"]],
		]);
		expect(sharesAt(setRows(drop(cell("e"), column("b", 0, 0))), 1)).toEqual([0.5, 0.5]);
	});

	it("is never offered the sidebar's end of its own plane", () => {
		expect(drop(cell("a"), end(P))).toBeNull();
	});
});

describe("drop: a cell of a strip, within its plane", () => {
	it("to a gap, out of the strip by the strip rules, the strip's gaps too", () => {
		expect(shown(setRows(drop(cell("b"), gap(0))))).toEqual(["b", "a", [["c"], ["d"]], "e"]);
		expect(shown(setRows(drop(cell("b"), gap(1))))).toEqual(["a", "b", [["c"], ["d"]], "e"]);
		expect(shown(setRows(drop(cell("b"), gap(2))))).toEqual(["a", [["c"], ["d"]], "b", "e"]);
		// d's column empties: it goes, b and c's takes the whole width.
		const out = setRows(drop(cell("d"), gap(3)));
		expect(shown(out)).toEqual(["a", [["b", "c"]], "e", "d"]);
		expect(sharesAt(out, 1)).toEqual([1]);
	});

	it("out of a strip of two, leaves the other a cell row", () => {
		const two = body(strip([["a"], 0.5], [["b"], 0.5]));
		const got = dropOp(cell("a"), gap(1), two, two);
		expect(got).toEqual({ op: "layout.set", args: { layout: body(one("b"), one("a")) } });
	});

	it("beside a cell alone, makes a strip with it, out of its own", () => {
		expect(shown(setRows(drop(cell("b"), side("a", "right"))))).toEqual([
			[["a"], ["b"]],
			[["c"], ["d"]],
			"e",
		]);
	});

	it("beside a cell of its own strip, regroups the strip", () => {
		// c out of b's column, into a new one right of it.
		const out = setRows(drop(cell("c"), side("b", "right")));
		expect(shown(out)).toEqual(["a", [["b"], ["c"], ["d"]], "e"]);
		for (const s of sharesAt(out, 1) ?? []) expect(s).toBeCloseTo(third);
		// d, alone in its column, to the left of b's: its column goes first.
		const left = setRows(drop(cell("d"), side("b", "left")));
		expect(shown(left)).toEqual(["a", [["d"], ["b", "c"]], "e"]);
		expect(sharesAt(left, 1)).toEqual([0.5, 0.5]);
	});

	it("beside its own strip where it already is, sends nothing", () => {
		expect(drop(cell("d"), side("c", "right"))).toBeNull();
		expect(drop(cell("d"), side("b", "right"))).toBeNull();
	});

	it("within its own column, the index counted as drawn", () => {
		expect(shown(setRows(drop(cell("c"), column("b", 0, 0))))).toEqual([
			"a",
			[["c", "b"], ["d"]],
			"e",
		]);
		expect(shown(setRows(drop(cell("b"), column("b", 0, 2))))).toEqual([
			"a",
			[["c", "b"], ["d"]],
			"e",
		]);
	});

	it("within its own column, sends nothing for the spots either side of itself", () => {
		expect(drop(cell("b"), column("b", 0, 0))).toBeNull();
		expect(drop(cell("b"), column("b", 0, 1))).toBeNull();
		expect(drop(cell("c"), column("b", 0, 2))).toBeNull();
		expect(drop(cell("d"), column("b", 1, 0))).toBeNull();
		expect(drop(cell("d"), column("b", 1, 1))).toBeNull();
	});

	it("to another column of its strip: a column it empties goes", () => {
		const out = setRows(drop(cell("d"), column("b", 0, 1)));
		expect(shown(out)).toEqual(["a", [["b", "d", "c"]], "e"]);
		expect(sharesAt(out, 1)).toEqual([1]);
		expect(shown(setRows(drop(cell("b"), column("b", 1, 1))))).toEqual([
			"a",
			[["c"], ["d", "b"]],
			"e",
		]);
	});

	it("into a column that is not there, sends nothing", () => {
		expect(drop(cell("a"), column("b", 5, 0))).toBeNull();
		expect(drop(cell("a"), column("e", 0, 0))).toBeNull();
		expect(drop(cell("a"), column("nope", 0, 0))).toBeNull();
	});
});

describe("drop: a cell onto another plane", () => {
	/** The rows a drop's `layout.transfer` carries, checked to name the cell and plane. */
	function transferRows(got: ReturnType<typeof drop>, cellId: string): Layout {
		expect(got?.op).toBe("layout.transfer");
		const args = got?.args as { cell_id: string; plane_id: string; layout: Layout };
		expect([args.cell_id, args.plane_id]).toEqual([cellId, Q]);
		return args.layout;
	}

	it("transfers it to a gap there, with the target's rows", () => {
		expect(shown(transferRows(drop(cell("a"), gap(0, Q)), "a"))).toEqual([
			"a",
			"x",
			[["y"], ["z"]],
		]);
		expect(shown(transferRows(drop(cell("b"), gap(2, Q)), "b"))).toEqual([
			"x",
			[["y"], ["z"]],
			"b",
		]);
	});

	it("transfers it beside a cell alone there, making a strip", () => {
		const rows = transferRows(drop(cell("a"), side("x", "left", Q)), "a");
		expect(shown(rows)).toEqual([
			[["a"], ["x"]],
			[["y"], ["z"]],
		]);
		expect(sharesAt(rows, 0)).toEqual([0.5, 0.5]);
	});

	it("transfers it beside a cell of a strip there, as a new column", () => {
		const rows = transferRows(drop(cell("e"), side("y", "right", Q)), "e");
		expect(shown(rows)).toEqual(["x", [["y"], ["e"], ["z"]]]);
		for (const s of sharesAt(rows, 1) ?? []) expect(s).toBeCloseTo(third);
	});

	it("transfers it into a strip's column there", () => {
		expect(shown(transferRows(drop(cell("e"), column("y", 1, 0, Q)), "e"))).toEqual([
			"x",
			[["y"], ["e", "z"]],
		]);
	});

	it("leaves its own plane's rows alone: that plane heals when it ships again", () => {
		const before = JSON.stringify(L);
		drop(cell("b"), side("x", "right", Q));
		expect(JSON.stringify(L)).toBe(before);
	});

	it("onto the plane's sidebar row, is a plain transfer to its end", () => {
		expect(dropOp(cell("d"), end(Q), L, emptyLayout())).toEqual({
			op: "cell.transfer",
			args: { cell_id: "d", plane_id: Q },
		});
	});

	it("sends nothing for a cell its plane does not hold", () => {
		expect(drop(cell("nope"), gap(0))).toBeNull();
	});
});

describe("placing", () => {
	it("leaves the rows given as they were", () => {
		const before = JSON.stringify(L);
		placed(L, "c", side("a", "left"));
		placed(L, "d", column("b", 0, 0));
		placed(L, "a", gap(3));
		expect(JSON.stringify(L)).toBe(before);
	});

	it("is null for a gap past the end", () => {
		expect(placed(L, "a", gap(9))).toBeNull();
	});
});

describe("a new cell's rows", () => {
	it("goes on its own row after a cell alone, or at the top", () => {
		expect(shown(withNewCell(L, "n", "a"))).toEqual(["a", "n", [["b", "c"], ["d"]], "e"]);
		expect(shown(withNewCell(L, "n", null))).toEqual(["n", "a", [["b", "c"], ["d"]], "e"]);
	});

	it("goes into the column under a cell of a strip, at any depth", () => {
		expect(shown(withNewCell(L, "n", "b"))).toEqual(["a", [["b", "n", "c"], ["d"]], "e"]);
		expect(shown(withNewCell(L, "n", "c"))).toEqual(["a", [["b", "c", "n"], ["d"]], "e"]);
		expect(shown(withNewCell(L, "n", "d"))).toEqual([
			"a",
			[
				["b", "c"],
				["d", "n"],
			],
			"e",
		]);
		expect(sharesAt(withNewCell(L, "n", "d"), 1)).toEqual([0.5, 0.5]);
	});

	it("goes on its own row at the end after the plane's last cell, even in a strip", () => {
		const tail = body(...L.body.slice(0, 2));
		expect(shown(withNewCell(tail, "n", "d"))).toEqual(["a", [["b", "c"], ["d"]], "n"]);
		expect(shown(withNewCell(L, "n", "e"))).toEqual(["a", [["b", "c"], ["d"]], "e", "n"]);
	});

	it("goes at the end after a cell no row holds", () => {
		expect(shown(withNewCell(L, "n", "gone"))).toEqual(["a", [["b", "c"], ["d"]], "e", "n"]);
		expect(shown(withNewCell(emptyLayout(), "n", "gone"))).toEqual(["n"]);
		expect(shown(withNewCell(emptyLayout(), "n", null))).toEqual(["n"]);
	});
});

describe("keys", () => {
	it("move the rows holding the selection one row up or down, as a block", () => {
		expect(shown(stepRows(L, ["b"], -1))).toEqual([[["b", "c"], ["d"]], "a", "e"]);
		expect(shown(stepRows(L, ["d"], 1))).toEqual(["a", "e", [["b", "c"], ["d"]]]);
		expect(shown(stepRows(L, ["c", "e"], -1))).toEqual([[["b", "c"], ["d"]], "e", "a"]);
	});

	it("move nothing at the edge or with nothing selected", () => {
		expect(stepRows(L, ["a"], -1)).toBeNull();
		expect(stepRows(L, ["e"], 1)).toBeNull();
		expect(stepRows(L, [], 1)).toBeNull();
	});

	it("reorder the rows by where the first of their cells is sent", () => {
		expect(shown(rowsInOrder(L, ["e", "a", "b", "c", "d"]))).toEqual([
			"e",
			"a",
			[["b", "c"], ["d"]],
		]);
		expect(rowsInOrder(L, ["a", "d", "e", "b", "c"])).toBeNull();
	});
});

describe("resizing a strip", () => {
	it("sets the strip at the new shares, the other rows as they are", () => {
		const rows = resized(L, "b", [0.3, 0.7]);
		expect(rows).toEqual(body(one("a"), strip([["b", "c"], 0.3], [["d"], 0.7]), one("e")));
	});

	it("sends nothing for the shares it has, the wrong count, or no strip", () => {
		expect(resized(L, "b", [0.50001, 0.49999])).toBeNull();
		expect(resized(L, "b", [1])).toBeNull();
		expect(resized(L, "a", [0.5, 0.5])).toBeNull();
	});
});

// -- Areas ----------------------------------------------------------------------

// p_one with every area:
//   top     t  |  strip [u] [v]
//   left    l1  |  l2
//   body    a  |  strip [b, c] [d]  |  e
//   right   r
//   bottom  z
const A: Layout = {
	top: [one("t"), strip([["u"], 0.5], [["v"], 0.5])],
	left: [one("l1"), one("l2")],
	body: L.body,
	right: [one("r")],
	bottom: [one("z")],
};

/** Every area as the eye sees it, empty ones left out. */
const every = (layout: Layout | null) =>
	layout
		? Object.fromEntries(AREAS.filter((a) => layout[a].length).map((a) => [a, shown(layout, a)]))
		: null;

const areaSpot = (area: Area, plane = P): Spot => ({ kind: "area", plane, area });

describe("areas: reading", () => {
	it("reads top, left, body, right, bottom", () => {
		expect(readingOrder(A)).toEqual(["t", "u", "v", "l1", "l2", "a", "b", "c", "d", "e", "r", "z"]);
	});

	it("seats a cell in its area, its row's place counted there", () => {
		expect(seatOf(A, "v")).toMatchObject({ area: "top", at: 1, column: 1, index: 0 });
		expect(seatOf(A, "l2")).toMatchObject({ area: "left", at: 1 });
		expect(seatOf(A, "c")).toMatchObject({ area: "body", at: 1, column: 0, index: 1 });
		expect(seatOf(A, "nope")).toBeNull();
		expect(["t", "l1", "a", "r", "z", "nope"].map((c) => areaOf(A, c))).toEqual([
			"top",
			"left",
			"body",
			"right",
			"bottom",
			null,
		]);
	});

	it("draws a plane that ships none all in body", () => {
		expect(plainLayout([{ id: "a" }, { id: "b" }])).toEqual(body(one("a"), one("b")));
	});

	it("tells layouts apart by area, shares aside", () => {
		expect(sameCells(A, { ...A })).toBe(true);
		expect(sameCells(body(one("a")), { ...emptyLayout(), top: [one("a")] })).toBe(false);
		const wider = resized(A, "u", [0.3, 0.7]);
		expect(wider && sameCells(wider, A)).toBe(true);
	});

	it("opens a line above a cell only within its area, the top of the plane in body", () => {
		const above = linesAbove(A);
		expect(above.get("a")).toBeNull();
		expect(above.get("l2")).toBe("l1");
		expect(["t", "l1", "r", "z", "u"].map((c) => above.has(c))).toEqual([
			false,
			false,
			false,
			false,
			false,
		]);
	});
});

describe("areas: drops within the plane", () => {
	const set = (cell: string, spot: Spot) => {
		const got = dropOp({ kind: "cell", plane: P, cell }, spot, A, A);
		return got ? every(setRows(got)) : null;
	};

	it("moves a cell from body to a gap in top, the strip rules where it left", () => {
		expect(set("b", gap(1, P, "top"))).toMatchObject({
			top: ["t", "b", [["u"], ["v"]]],
			body: ["a", [["c"], ["d"]], "e"],
		});
	});

	it("moves a cell into a rail and out of one", () => {
		expect(set("a", gap(0, P, "right"))).toMatchObject({
			right: ["a", "r"],
			body: [[["b", "c"], ["d"]], "e"],
		});
		expect(set("l1", gap(3, P, "body"))).toMatchObject({
			left: ["l2"],
			body: ["a", [["b", "c"], ["d"]], "e", "l1"],
		});
	});

	it("moves a cell out of a strip in top to the bottom, the strip a cell row after", () => {
		expect(set("u", gap(1, P, "bottom"))).toMatchObject({
			top: ["t", "v"],
			bottom: ["z", "u"],
		});
	});

	it("makes strips in top and bottom, never in a rail", () => {
		expect(set("z", side("t", "right", P, "top"))).toMatchObject({
			top: [
				[["t"], ["z"]],
				[["u"], ["v"]],
			],
		});
		expect(set("a", column("u", 1, 1, P, "top"))).toMatchObject({
			top: ["t", [["u"], ["v", "a"]]],
		});
		expect(set("a", side("l1", "left", P, "left"))).toBeNull();
		expect(set("a", side("r", "right", P, "right"))).toBeNull();
		expect(set("a", column("l1", 0, 0, P, "left"))).toBeNull();
	});

	it("lands on an empty area as its only row, on one with rows last", () => {
		const bare: Layout = { ...emptyLayout(), body: [one("a"), one("b")] };
		for (const area of ["top", "left", "right", "bottom"] as const) {
			const got = placed(bare, "a", areaSpot(area));
			expect(got?.[area]).toEqual([one("a")]);
			expect(got?.body).toEqual([one("b")]);
		}
		expect(set("a", areaSpot("left"))).toMatchObject({ left: ["l1", "l2", "a"] });
		expect(set("a", areaSpot("body"))).toMatchObject({ body: [[["b", "c"], ["d"]], "e", "a"] });
	});

	it("sends nothing for a spot that leaves the cell where it is", () => {
		expect(set("z", areaSpot("bottom"))).toBeNull();
		expect(set("l1", gap(0, P, "left"))).toBeNull();
		expect(set("l1", gap(1, P, "left"))).toBeNull();
		expect(set("t", gap(9, P, "top"))).toBeNull();
	});
});

describe("areas: drops onto another plane", () => {
	const BQ: Layout = { ...LQ, left: [one("w")] };
	const to = (cell: string, spot: Spot) => dropOp({ kind: "cell", plane: P, cell }, spot, A, BQ);

	it("lands in the target's area, its other areas kept", () => {
		const got = to("t", areaSpot("bottom", Q));
		expect(got?.op).toBe("layout.transfer");
		const layout = (got?.args as { layout: Layout }).layout;
		expect(every(layout)).toEqual({
			left: ["w"],
			body: ["x", [["y"], ["z"]]],
			bottom: ["t"],
		});
		expect(every(transferLayout(to("r", gap(0, Q, "left"))))).toMatchObject({ left: ["r", "w"] });
	});

	it("is not offered beside a cell in the target's rail", () => {
		expect(to("r", side("w", "left", Q, "left"))).toBeNull();
	});
});

/** The layout a `layout.transfer` carries. */
function transferLayout(got: ReturnType<typeof dropOp>): Layout {
	expect(got?.op).toBe("layout.transfer");
	return (got?.args as { layout: Layout }).layout;
}

describe("areas: Move to", () => {
	it("takes a cell out of where it is and puts it last in the area", () => {
		for (const from of ["t", "u", "l1", "b", "r", "z"]) {
			const own = areaOf(A, from);
			for (const area of AREAS) {
				const got = movedTo(A, from, area);
				if (own === area && JSON.stringify(A[area].at(-1)) === JSON.stringify(one(from))) {
					expect(got).toBeNull();
					continue;
				}
				expect(got && areaOf(got, from)).toBe(area);
				expect(got?.[area].at(-1)).toEqual(one(from));
				expect(readingOrder(got as Layout).sort()).toEqual(readingOrder(A).sort());
			}
		}
	});

	it("keeps the strip rules where the cell left", () => {
		expect(every(movedTo(A, "u", "left"))).toMatchObject({
			top: ["t", "v"],
			left: ["l1", "l2", "u"],
		});
		expect(every(movedTo(A, "d", "right"))).toMatchObject({
			body: ["a", [["b", "c"]], "e"],
			right: ["r", "d"],
		});
	});

	it("is null for a cell already last there, or one no area holds", () => {
		expect(movedTo(A, "z", "bottom")).toBeNull();
		expect(movedTo(A, "e", "body")).toBeNull();
		expect(movedTo(A, "nope", "top")).toBeNull();
	});

	it("leaves the layout given as it was", () => {
		const before = JSON.stringify(A);
		movedTo(A, "b", "left");
		movedTo(A, "u", "bottom");
		expect(JSON.stringify(A)).toBe(before);
	});
});

describe("areas: creating", () => {
	it("lands in the area of the cell it comes after", () => {
		expect(every(withNewCell(A, "n", "t"))).toMatchObject({ top: ["t", "n", [["u"], ["v"]]] });
		expect(every(withNewCell(A, "n", "l1"))).toMatchObject({ left: ["l1", "n", "l2"] });
		expect(every(withNewCell(A, "n", "r"))).toMatchObject({ right: ["r", "n"] });
		expect(every(withNewCell(A, "n", "z"))).toMatchObject({ bottom: ["z", "n"] });
	});

	it("goes on its own row at an area's end after its last cell, in a strip too", () => {
		expect(every(withNewCell(A, "n", "v"))).toMatchObject({ top: ["t", [["u"], ["v"]], "n"] });
		expect(every(withNewCell(A, "n", "u"))).toMatchObject({
			top: ["t", [["u", "n"], ["v"]]],
		});
	});

	it("goes at the top of body for none, at the end of body for a cell no area holds", () => {
		expect(withNewCell(A, "n", null).body[0]).toEqual(one("n"));
		expect(withNewCell(A, "n", "gone").body.at(-1)).toEqual(one("n"));
		expect(withNewCell(A, "n", null).top).toBe(A.top);
	});
});

describe("areas: keys", () => {
	it("step rows within their area, never across", () => {
		expect(every(stepRows(A, ["l2"], -1))).toMatchObject({ left: ["l2", "l1"] });
		expect(stepRows(A, ["l1"], -1)).toBeNull();
		expect(stepRows(A, ["t"], -1)).toBeNull();
		expect(stepRows(A, ["z"], 1)).toBeNull();
		expect(stepRows(A, ["z"], -1)).toBeNull();
		expect(every(stepRows(A, ["u"], -1))).toMatchObject({ top: [[["u"], ["v"]], "t"] });
	});

	it("step nothing for a selection across areas", () => {
		expect(stepRows(A, ["l2", "a"], 1)).toBeNull();
	});

	it("reorder rows within each area, every row kept in its area", () => {
		const got = rowsInOrder(A, ["l2", "l1", "z", "e", "a", "b", "c", "d", "v", "u", "t", "r"]);
		expect(every(got)).toEqual({
			top: [[["u"], ["v"]], "t"],
			left: ["l2", "l1"],
			body: ["e", "a", [["b", "c"], ["d"]]],
			right: ["r"],
			bottom: ["z"],
		});
		expect(rowsInOrder(A, readingOrder(A))).toBeNull();
	});
});

describe("areas: resizing", () => {
	it("resizes a strip in top, the other areas as they are", () => {
		const got = resized(A, "u", [0.3, 0.7]);
		expect(got?.top[1]).toEqual(strip([["u"], 0.3], [["v"], 0.7]));
		expect(got?.body).toBe(A.body);
	});
});
