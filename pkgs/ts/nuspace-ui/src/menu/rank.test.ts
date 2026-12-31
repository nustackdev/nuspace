import { describe, expect, it } from "vitest";
import type { Recipe } from "../core/wire";
import { menuGroups, menuList, menuMatch, menuSize, ranked } from "./rank";

const recipe = (id: string, title: string, about = "", group = ""): Recipe => ({
	...{ id, title, about, group },
	...{ icon: "", docs: "", args: [], writes: "", is_page: false, is_block: true },
});

const BLOCKS = [
	recipe("nuspace.markdown", "Prose", "Text a person edits, kept as markdown."),
	recipe("nuspace.program", "Program"),
	recipe("nuspace.lens", "Lens", "Browses the whole space."),
	recipe("nuspace.page_lens", "Page lens"),
];

const MIXED = [
	recipe("demos.memes", "Memes", "", "fun"),
	recipe("nuspace.prose", "Prose", "", "text"),
	recipe("logs.logs", "Logs"),
	recipe("nuspace.slider", "Slider", "Drag a number.", "inputs"),
	recipe("demos.mnist", "MNIST"),
	recipe("maps.map", "Map", "", "fun"),
];

const ids = (query: string, items: Recipe[], group: string | null = null) =>
	menuList(query, group, items).rows.map((r) => r.id);
/** The titles of the sections, each with its rows and what is at their ends. */
const shape = (query: string, items = MIXED, group: string | null = null) =>
	menuList(query, group, items).sections.map((s) => [
		s.title,
		...s.rows.map((r) => (r.aside ? `${r.recipe.title} ${r.aside}` : r.recipe.title)),
	]);

describe("the rows of a menu", () => {
	it("keep the order they came in, and rank by where a query hit", () => {
		expect(ids("", BLOCKS)).toEqual(BLOCKS.map((b) => b.id));
		expect(ids("lens", BLOCKS)).toEqual(["nuspace.lens", "nuspace.page_lens"]);
		// The title's start, then a word's start, then what it is about.
		expect(ids("p", BLOCKS)).toEqual(["nuspace.markdown", "nuspace.program", "nuspace.page_lens"]);
		expect(ids("whole", BLOCKS)).toEqual(["nuspace.lens"]);
		expect(ids("zzz", BLOCKS)).toEqual([]);
	});

	it("rank a name over a group, a group over what it is about, and the package last", () => {
		const items = [
			recipe("data.rows", "Rows"),
			recipe("a.one", "One", "Some data."),
			recipe("a.two", "Two", "", "data"),
			recipe("a.data_three", "Three"),
		];
		expect(ids("data", items)).toEqual(["a.data_three", "a.two", "a.one", "data.rows"]);
	});

	it("are found by the id once there is a dot, under their packages again", () => {
		expect(shape("nuspace.")).toEqual([["nuspace", "Prose", "Slider"]]);
		expect(shape("de.mn")).toEqual([["demos", "MNIST"]]);
		expect(shape("nus.mark", [...BLOCKS, ...MIXED])).toEqual([["nuspace", "Prose markdown"]]);
		expect(ids("nope.", MIXED)).toEqual([]);
	});

	it("light a word's start before an earlier hit inside a word", () => {
		expect(menuMatch("le", "Sole lens")).toEqual([5, 7]);
		expect(menuMatch("ole", "Sole lens")).toEqual([1, 4]);
		expect(menuMatch("x", "Sole lens")).toBeNull();
		expect(menuMatch("", "Sole lens")).toBeNull();
	});
});

describe("the packages of a menu", () => {
	it("title the rows, nuspace first and the rest as they came, each as it lists its own", () => {
		expect(shape("")).toEqual([
			["nuspace", "Prose", "Slider"],
			["demos", "Memes", "MNIST"],
			["logs", "Logs"],
			["maps", "Map"],
		]);
		expect(menuSize(MIXED)).toEqual({ rows: 6, titles: 4, groups: true });
	});

	it("have no titles when there is one", () => {
		expect(shape("", BLOCKS)).toEqual([["", "Prose", "Program", "Lens", "Page lens"]]);
		expect(menuSize(BLOCKS)).toEqual({ rows: 4, titles: 0, groups: false });
		expect(menuSize([])).toEqual({ rows: 0, titles: 0, groups: false });
	});

	it("go to the ends of the rows while something is typed, the id where only the name matched", () => {
		expect(shape("m")).toEqual([["", "Memes demos", "MNIST demos", "Map maps"]]);
		expect(shape("markd", BLOCKS)).toEqual([["", "Prose nuspace.markdown"]]);
	});
});

describe("the groups of a menu", () => {
	it("are in the order of the list, and say whether the query finds any in them", () => {
		const all = [
			{ group: "text", any: true },
			{ group: "inputs", any: true },
			{ group: "fun", any: true },
		];
		expect(menuGroups("", MIXED)).toEqual(all);
		expect(menuGroups("slid", MIXED).filter((g) => g.any)).toEqual([all[1]]);
		expect(menuGroups("", BLOCKS)).toEqual([]);
	});

	it("narrow the list, and what is only outside of one says so", () => {
		expect(shape("", MIXED, "fun")).toEqual([
			["demos", "Memes"],
			["maps", "Map"],
		]);
		expect(shape("me", MIXED, "fun")).toEqual([["", "Memes demos"]]);
		expect(shape("slid", MIXED, "fun")).toEqual([["Not in fun", "Slider nuspace"]]);
		expect(shape("zzz", MIXED, "fun")).toEqual([]);
	});
});

describe("the pages to move to", () => {
	it("rank as Recipes do, and a dot is only a dot", () => {
		const pages = [
			{ id: "quiet-breeze-1", title: "Notes", about: "/c/plan/notes" },
			{ id: "calm-lake-2", title: "Plan v1.2", about: "/c/plan-v1-2" },
		];
		expect(ranked("", pages)).toEqual(pages);
		expect(ranked("plan", pages).map((p) => p.title)).toEqual(["Plan v1.2", "Notes"]);
		expect(ranked("v1.2", pages).map((p) => p.title)).toEqual(["Plan v1.2"]);
		expect(ranked("breeze", pages).map((p) => p.title)).toEqual(["Notes"]);
	});
});
