// What a Page says, as the browser reads it: what is off until it is said, what
// the switches come to together, and a List as its changes make it.

import { type Frame, OP_ERROR } from "@nustackdev/ui-core";
import { nodeAt, register, tree } from "@nustackdev/ui-kit";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { landed } from "../core/frames";
import { hasDrawn } from "../core/place";
import { ARRANGEMENT, LISTED, MEMBERSHIP, TYPES, VIEW, VIEWPORT } from "../core/wire";
import { applyList, canOf, coerceKind, pageEntry } from "./ref";

describe("the kind", () => {
	it("is a document with nothing on until it is said", () => {
		expect(coerceKind({})).toEqual({
			arrangement: null,
			lazy: false,
			can: { arrange: false, sides: false, append: false, insert: false, remove: false },
			view: { width: "doc", frame: "full", gutter: true },
			viewport: { scroll: false, screen: false, virtualize: false },
		});
	});

	it("reads each by its whole name, and what it doesn't know as if it weren't there", () => {
		const kind = coerceKind({
			[ARRANGEMENT.kind]: "list",
			[ARRANGEMENT.lazyEnabled]: true,
			[VIEW.width]: "board",
			[VIEW.frame]: "bare",
			[VIEW.gutter]: false,
			[VIEWPORT.scrollEnabled]: true,
			[VIEWPORT.virtualizeEnabled]: true,
		});
		expect(kind).toMatchObject({ arrangement: "list", lazy: true });
		expect(kind.view).toEqual({ width: "board", frame: "bare", gutter: false });
		expect(kind.viewport).toEqual({ scroll: true, screen: false, virtualize: true });
		expect(coerceKind({ [VIEW.width]: "page", [ARRANGEMENT.kind]: "zones" })).toMatchObject({
			arrangement: null,
			view: { width: "doc" },
		});
	});
});

describe("what a person can do", () => {
	const can = (kind: "list" | "layout" | null, arrange: boolean, add: boolean, remove: boolean) =>
		canOf(kind, {
			[ARRANGEMENT.enabled]: arrange,
			[MEMBERSHIP.addEnabled]: add,
			[MEMBERSHIP.removeEnabled]: remove,
		});

	it("is everything with all on, and drops beside a block only on a layout", () => {
		const all = { arrange: true, sides: true, append: true, insert: true, remove: true };
		expect(can("layout", true, true, true)).toEqual(all);
		expect(can("list", true, true, true)).toEqual({ ...all, sides: false });
	});

	it("is adding only at the end with the arrangement off", () => {
		expect(can("layout", false, true, true)).toEqual({
			arrange: false,
			sides: false,
			append: true,
			insert: false,
			remove: true,
		});
	});

	it("is no adding or removing with these off, and nothing with no arrangement", () => {
		expect(can("layout", true, false, true)).toMatchObject({ append: false, insert: false });
		expect(can("layout", true, true, false).remove).toBe(false);
		expect(Object.values(can(null, true, true, true))).toEqual(Array(5).fill(false));
	});
});

it("has drawn with its rows, its first blocks, or once it says that it has neither", () => {
	const drew = (kind?: string, more = {}) => hasDrawn({ [ARRANGEMENT.kind]: kind, ...more });
	expect([undefined, "list", "layout", "none"].map((kind) => drew(kind))).toEqual([
		...[false, false, false],
		true,
	]);
	expect(drew("list", { [LISTED]: [] })).toBe(true);
	expect(drew("layout", { [ARRANGEMENT.rows]: [] })).toBe(true);
});

describe("a list", () => {
	const make = (there: string, change: string, said: unknown) =>
		applyList([...there], change, said)?.join("") ?? null;

	it("takes blocks in after one that is there, or first, and moves those it has", () => {
		expect(make("ab", ARRANGEMENT.insert, { ids: ["x", "y"], after: "a" })).toBe("axyb");
		expect(make("ab", ARRANGEMENT.insert, { ids: ["x"], after: "" })).toBe("xab");
		expect(make("abcd", ARRANGEMENT.insert, { ids: ["a", "b"], after: "c" })).toBe("cabd");
		expect(make("ab", ARRANGEMENT.insert, { ids: ["x", "y", "x"], after: "a" })).toBe("axyb");
		expect(make("ab", ARRANGEMENT.insert, { ids: ["x"], after: "z" })).toBeNull();
		expect(make("ab", ARRANGEMENT.insert, { ids: ["a"], after: "a" })).toBeNull();
	});

	it("lets some go, one it doesn't have too, or all", () => {
		expect(make("abc", ARRANGEMENT.remove, { ids: ["b", "z"] })).toBe("ac");
		expect(make("abc", ARRANGEMENT.clear, {})).toBe("");
	});

	describe("on its node", () => {
		const PATH = ["listed"];
		let sent: Frame[];
		const says = (op: string, payload: unknown) => {
			tree.dispatch({ op, ref: PATH, payload });
			landed();
		};
		const there = () => nodeAt(PATH)?.props[LISTED];

		beforeEach(() => {
			register(
				TYPES.pageRun,
				pageEntry(() => null),
			);
			sent = [];
			tree.setSender((f) => sent.push(f as Frame));
			tree.write([[PATH[0], TYPES.pageRun]], {});
		});
		afterEach(() => {
			tree.setSender(null);
			tree.remove(PATH);
		});

		it("that is only cleared is empty once the next frame brought nothing", () => {
			says(ARRANGEMENT.clear, {});
			expect(there()).toBeUndefined();
			says(ARRANGEMENT.remove, { ids: ["a"] });
			expect(there()).toEqual([]);
		});

		it("shows from its first insert on, which may be of none", () => {
			says(ARRANGEMENT.clear, {});
			expect(there()).toBeUndefined();
			says(ARRANGEMENT.insert, { ids: [], after: "" });
			expect(there()).toEqual([]);
			says(ARRANGEMENT.insert, { ids: ["a"], after: "" });
			says(ARRANGEMENT.clear, {});
			expect(there()).toEqual([]);
		});

		it("stays as it is after a change that can't be made, and says so", () => {
			says(ARRANGEMENT.insert, { ids: ["a"], after: "" });
			says(ARRANGEMENT.insert, { ids: ["b"], after: "z" });
			expect(there()).toEqual(["a"]);
			expect(sent.map((f) => f.op)).toEqual([OP_ERROR]);
		});
	});
});
