// What goes out for rows that somebody made: all of them to a Layout, and to a
// List the spot, by what is next to it.

import { beforeEach, expect, it, vi } from "vitest";
import { ARRANGEMENT, emitPage, type Row } from "../core/wire";
import { place, remembered, spotBack, spotOf, under } from "./writes";

vi.mock("../core/wire", async (real) => ({
	...(await real<typeof import("../core/wire")>()),
	emitPage: vi.fn(),
}));

const PAGE = ["pages", "run"];
const plain = (ids: string) => [...ids].map((block): Row => ({ kind: "block", block }));
const sent = () => vi.mocked(emitPage).mock.calls.map(([, event, said]) => [event, said]);

beforeEach(() => vi.mocked(emitPage).mockClear());

it("puts a new one under a block, above the first, or anywhere on an empty page", () => {
	expect(under(["a", "b"], "b")).toEqual({ after: "b" });
	expect(under(["a", "b"], null)).toEqual({ before: "a" });
	expect(under([], null)).toEqual({});
});

it("says a spot by what is above it, and at the top by what is below", () => {
	expect(spotOf(plain("abc"), ["b"])).toEqual({ after: "a" });
	expect(spotOf(plain("abcd"), ["a", "b"])).toEqual({ before: "c" });
	expect(spotOf(plain("ab"), ["a", "b"])).toEqual({});
});

it("sends a layout all its rows, and a list one place, for all that move", () => {
	place(PAGE, "layout", plain("cab"), ["c"]);
	place(PAGE, "layout", plain("cab"), []);
	place(PAGE, "list", plain("acbd"), ["b", "c"]);
	place(PAGE, "list", plain("xab"), ["x"]);
	expect(sent()).toEqual([
		[ARRANGEMENT.place, { blocks: ["c"], at: { rows: plain("cab") } }],
		[ARRANGEMENT.place, { blocks: [], at: { rows: plain("cab") } }],
		[ARRANGEMENT.place, { blocks: ["c", "b"], at: { after: "a" } }],
		[ARRANGEMENT.place, { blocks: ["x"], at: { before: "a" } }],
	]);
});

it("remembers where the blocks were that are gone, as the others move", () => {
	expect(remembered([], ["a", "b"])).toEqual(["a", "b"]);
	expect(remembered(["a", "b", "c"], ["a", "c"])).toEqual(["a", "b", "c"]);
	expect(remembered(["a", "b", "c"], ["c", "b"])).toEqual(["a", "c", "b"]);
	expect(remembered(["a", "b", "c", "d"], ["d", "a", "x"])).toEqual(["d", "a", "b", "c", "x"]);
});

it("sends one back behind the nearest that is there still", () => {
	const was = ["a", "b", "c", "d"];
	expect(spotBack(was, ["c"], ["a", "b", "d"])).toEqual({ after: "b" });
	expect(spotBack(was, ["c"], ["a", "d"])).toEqual({ after: "a" });
	expect(spotBack(was, ["a", "b"], ["c", "d"])).toEqual({ before: "c" });
	expect(spotBack(was, ["a"], [])).toEqual({});
});
