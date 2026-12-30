// The layout model: reading order, and above all the rows a drop, a key, a
// resize or a create sends. Given a drag source and a drop spot, which drop
// goes out with which rows, or none.

import { describe, expect, it } from "vitest";
import type { Row } from "../../core/wire";
import {
	coerceRows,
	drawnRows,
	linesAbove,
	placed,
	readingOrder,
	resized,
	rowKey,
	type Spot,
	sharesOf,
	stepRows,
	withColumn,
	withoutBlock,
} from "./model";

const third = 1 / 3;

const one = (block: string): Row => ({ kind: "block", block });
const strip = (...columns: [string[], number][]): Row => ({
	kind: "strip",
	columns: columns.map(([blocks, share]) => ({ blocks, share })),
});

// a  |  strip [b, c] [d]  |  e
const L: Row[] = [one("a"), strip([["b", "c"], 0.5], [["d"], 0.5]), one("e")];

const gap = (index: number): Spot => ({ kind: "gap", index });
const side = (block: string, side: "left" | "right"): Spot => ({ kind: "side", block, side });
const column = (row: string, column: number, index: number): Spot => ({
	kind: "column",
	row,
	column,
	index,
});

/** A drop of a Block of `L`. */
const drop = (block: string, spot: Spot) => placed(L, block, spot);

/** What the eye sees: a Block row as its Block, a strip as its columns' Blocks. */
const shown = (rows: readonly Row[] | null | undefined) =>
	rows?.map((r) => (r.kind === "block" ? r.block : r.columns.map((c) => c.blocks))) ?? null;

/** The shares of the strip at `at`. */
const sharesAt = (rows: readonly Row[] | null | undefined, at: number) => {
	const r = rows?.[at];
	return r?.kind === "strip" ? r.columns.map((c) => c.share) : null;
};

describe("reading order", () => {
	it("is row by row, a strip column by column", () => {
		expect(readingOrder(L)).toEqual(["a", "b", "c", "d", "e"]);
	});

	it("names a row by its first block", () => {
		expect(L.map(rowKey)).toEqual(["a", "b", "e"]);
	});
});

describe("a line above a block", () => {
	it("opens after the block drawn above it, the top of the page for the first", () => {
		const above = linesAbove([one("x"), ...L]);
		expect(above.get("x")).toBeNull();
		expect(above.get("a")).toBe("x");
		expect(above.get("c")).toBe("b");
	});

	it("has no place under a strip or atop a strip's column", () => {
		const above = linesAbove(L);
		expect(["b", "d", "e"].map((c) => above.has(c))).toEqual([false, false, false]);
	});
});

describe("strip rules", () => {
	it("takes a block out: an empty column goes, the rest rescale", () => {
		const out = withoutBlock(
			[
				{ blocks: ["b", "c"], share: 0.25 },
				{ blocks: ["d"], share: 0.75 },
			],
			"d",
		);
		expect(out).toEqual([{ blocks: ["b", "c"], share: 1 }]);
	});

	it("gives a new column 1 / n, the rest giving it up in proportion", () => {
		const out = withColumn([{ blocks: ["b"], share: 1 }], 0, ["a"]);
		expect(out).toEqual([
			{ blocks: ["a"], share: 0.5 },
			{ blocks: ["b"], share: 0.5 },
		]);
	});

	it("turns sizes into shares summing to 1", () => {
		const shares = sharesOf([33.3333, 66.6667]);
		expect(shares[0] + shares[1]).toBe(1);
		expect(shares[0]).toBeCloseTo(third);
	});
});

describe("drop: a block alone, within its page", () => {
	it("moves its row to a gap", () => {
		expect(shown(drop("a", gap(2)))).toEqual([[["b", "c"], ["d"]], "a", "e"]);
		expect(shown(drop("e", gap(0)))).toEqual(["e", "a", [["b", "c"], ["d"]]]);
		expect(shown(drop("a", gap(3)))).toEqual([[["b", "c"], ["d"]], "e", "a"]);
	});

	it("sends nothing for the gaps either side of itself", () => {
		expect(drop("a", gap(0))).toBeNull();
		expect(drop("a", gap(1))).toBeNull();
		expect(drop("e", gap(2))).toBeNull();
		expect(drop("e", gap(3))).toBeNull();
	});

	it("beside a block alone, makes a strip of the two in that row's place", () => {
		const right = drop("a", side("e", "right"));
		expect(shown(right)).toEqual([
			[["b", "c"], ["d"]],
			[["e"], ["a"]],
		]);
		expect(sharesAt(right, 1)).toEqual([0.5, 0.5]);
		expect(shown(drop("a", side("e", "left")))).toEqual([
			[["b", "c"], ["d"]],
			[["a"], ["e"]],
		]);
	});

	it("beside itself, sends nothing", () => {
		expect(drop("a", side("a", "left"))).toBeNull();
		expect(drop("a", side("a", "right"))).toBeNull();
	});

	it("beside a block in a strip, adds a column on that side of its column", () => {
		const left = drop("e", side("d", "left"));
		expect(shown(left)).toEqual(["a", [["b", "c"], ["e"], ["d"]]]);
		for (const s of sharesAt(left, 1) ?? []) expect(s).toBeCloseTo(third);
		expect(shown(drop("e", side("b", "left")))).toEqual(["a", [["e"], ["b", "c"], ["d"]]]);
		expect(shown(drop("a", side("d", "right")))).toEqual([[["b", "c"], ["d"], ["a"]], "e"]);
	});

	it("into a strip's column, at the index as drawn", () => {
		expect(shown(drop("a", column("b", 1, 1)))).toEqual([
			[
				["b", "c"],
				["d", "a"],
			],
			"e",
		]);
		expect(shown(drop("e", column("b", 0, 0)))).toEqual(["a", [["e", "b", "c"], ["d"]]]);
		expect(sharesAt(drop("e", column("b", 0, 0)), 1)).toEqual([0.5, 0.5]);
	});
});

describe("drop: a block of a strip, within its page", () => {
	it("to a gap, out of the strip by the strip rules, the strip's gaps too", () => {
		expect(shown(drop("b", gap(0)))).toEqual(["b", "a", [["c"], ["d"]], "e"]);
		expect(shown(drop("b", gap(1)))).toEqual(["a", "b", [["c"], ["d"]], "e"]);
		expect(shown(drop("b", gap(2)))).toEqual(["a", [["c"], ["d"]], "b", "e"]);
		// d's column empties: it goes, b and c's takes the whole width.
		const out = drop("d", gap(3));
		expect(shown(out)).toEqual(["a", [["b", "c"]], "e", "d"]);
		expect(sharesAt(out, 1)).toEqual([1]);
	});

	it("out of a strip of two, leaves the other a block row", () => {
		const two: Row[] = [strip([["a"], 0.5], [["b"], 0.5])];
		const got = placed(two, "a", gap(1));
		expect(got).toEqual([one("b"), one("a")]);
	});

	it("beside a block alone, makes a strip with it, out of its own", () => {
		expect(shown(drop("b", side("a", "right")))).toEqual([[["a"], ["b"]], [["c"], ["d"]], "e"]);
	});

	it("beside a block of its own strip, regroups the strip", () => {
		// c out of b's column, into a new one right of it.
		const out = drop("c", side("b", "right"));
		expect(shown(out)).toEqual(["a", [["b"], ["c"], ["d"]], "e"]);
		for (const s of sharesAt(out, 1) ?? []) expect(s).toBeCloseTo(third);
		// d, alone in its column, to the left of b's: its column goes first.
		const left = drop("d", side("b", "left"));
		expect(shown(left)).toEqual(["a", [["d"], ["b", "c"]], "e"]);
		expect(sharesAt(left, 1)).toEqual([0.5, 0.5]);
	});

	it("beside its own strip where it already is, sends nothing", () => {
		expect(drop("d", side("c", "right"))).toBeNull();
		expect(drop("d", side("b", "right"))).toBeNull();
	});

	it("within its own column, the index counted as drawn", () => {
		expect(shown(drop("c", column("b", 0, 0)))).toEqual(["a", [["c", "b"], ["d"]], "e"]);
		expect(shown(drop("b", column("b", 0, 2)))).toEqual(["a", [["c", "b"], ["d"]], "e"]);
	});

	it("within its own column, sends nothing for the spots either side of itself", () => {
		expect(drop("b", column("b", 0, 0))).toBeNull();
		expect(drop("b", column("b", 0, 1))).toBeNull();
		expect(drop("c", column("b", 0, 2))).toBeNull();
		expect(drop("d", column("b", 1, 0))).toBeNull();
		expect(drop("d", column("b", 1, 1))).toBeNull();
	});

	it("to another column of its strip: a column it empties goes", () => {
		const out = drop("d", column("b", 0, 1));
		expect(shown(out)).toEqual(["a", [["b", "d", "c"]], "e"]);
		expect(sharesAt(out, 1)).toEqual([1]);
		expect(shown(drop("b", column("b", 1, 1)))).toEqual(["a", [["c"], ["d", "b"]], "e"]);
	});

	it("into a column that is not there, sends nothing", () => {
		expect(drop("a", column("b", 5, 0))).toBeNull();
		expect(drop("a", column("e", 0, 0))).toBeNull();
		expect(drop("a", column("nope", 0, 0))).toBeNull();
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
});

describe("resizing a strip", () => {
	it("sets the strip at the new shares, the other rows as they are", () => {
		const rows = resized(L, "b", [0.3, 0.7]);
		expect(rows).toEqual([one("a"), strip([["b", "c"], 0.3], [["d"], 0.7]), one("e")]);
	});

	it("sends nothing for the shares it has, the wrong count, or no strip", () => {
		expect(resized(L, "b", [0.50001, 0.49999])).toBeNull();
		expect(resized(L, "b", [1])).toBeNull();
		expect(resized(L, "a", [0.5, 0.5])).toBeNull();
	});
});

describe("what is drawn", () => {
	const keys = (rows: ReturnType<typeof drawnRows>) =>
		rows.map((r) => (r.strip ? [r.key, ...r.columns.map((c) => c.key)] : r.key));

	it("is named by the first Block at first", () => {
		expect(keys(drawnRows(L, []))).toEqual(["a", ["b", "b", "d"], "e"]);
	});

	it("keeps its names when the first Block goes, and a strip stays one for the last Block in it", () => {
		const first = drawnRows(L, []);
		const without = drawnRows([one("a"), strip([["c"], 0.5], [["d"], 0.5]), one("e")], first);
		expect(keys(without)).toEqual(["a", ["b", "b", "d"], "e"]);
		const left = drawnRows([one("a"), one("d"), one("e")], without);
		expect(keys(left)).toEqual(["a", ["b", "d"], "e"]);
		expect(left[1].columns).toEqual([{ key: "d", blocks: ["d"], share: 1 }]);
	});

	it("gives a Block that leaves a new name, and the row the most of its Blocks went to the old one", () => {
		const out = drawnRows(
			[one("b"), one("a"), strip([["c"], 0.5], [["d"], 0.5])],
			drawnRows(L, []),
		);
		expect(keys(out)).toEqual(["b+", "a", ["b", "b", "d"]]);
		// The same again changes nothing, and no two are ever called the same.
		expect(
			keys(
				drawnRows(
					out.map((r) => r.row),
					out,
				),
			),
		).toEqual(keys(out));
		const back = drawnRows(L, out);
		expect(new Set(back.map((r) => r.key)).size).toBe(3);
	});
});

describe("the rows a page sends", () => {
	const block = (id: string): Row => ({ kind: "block", block: id });
	const strip = (...columns: [string[], number][]) => ({
		kind: "strip",
		columns: columns.map(([blocks, share]) => ({ blocks, share })),
	});

	it("have each block once, where it is first", () => {
		const raw = [block("a"), block("a"), strip([["b", "b"], 0.5], [["a", "c"], 0.5])];
		expect(coerceRows(raw)).toEqual([block("a"), strip([["b"], 0.5], [["c"], 0.5])]);
	});

	it("have a strip with one block left as that block, and none with none", () => {
		expect(coerceRows([strip([["a"], 0.4], [[], 0.6]), strip([[], 1])])).toEqual([block("a")]);
	});

	it("have shares that add up to 1", () => {
		const [row] = coerceRows([strip([["a"], 1], [["b"], 3])]);
		expect(row.kind === "strip" && row.columns.map((c) => c.share)).toEqual([0.25, 0.75]);
	});

	it("are only what is a row", () => {
		const raw = [null, 3, { kind: "x" }, { kind: "block" }, { kind: "strip" }, block("a")];
		expect(coerceRows(raw)).toEqual([block("a")]);
		expect(coerceRows("nope")).toEqual([]);
	});
});
