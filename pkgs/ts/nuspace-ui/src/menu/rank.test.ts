import { describe, expect, it } from "vitest";
import { menuMatch, menuPackages, menuRows, type Ranked } from "./rank";

const recipe = (id: string, title: string, about = ""): Ranked => ({ id, title, about });

const BLOCKS = [
	recipe("nuspace.markdown", "Prose", "Text a person edits, kept as markdown."),
	recipe("nuspace.program", "Program"),
	recipe("nuspace.lens", "Lens", "Browses the whole space."),
	recipe("nuspace.page_lens", "Page lens"),
];

const MIXED = [
	recipe("demos.memes", "Memes"),
	recipe("nuspace.prose", "Prose"),
	recipe("logs.logs", "Logs"),
	recipe("nuspace.slider", "Slider"),
	recipe("demos.mnist", "MNIST"),
];

const ids = (query: string, items: Ranked[]) =>
	menuRows(menuPackages(query, items)).map((i) => i.id);
const shape = (query: string, lit?: string) =>
	menuPackages(query, MIXED, lit).map((p) => [p.titled ? p.name : null, p.items.length, p.open]);

describe("the rows of a menu", () => {
	it("keep the order they came in, and rank by where a query hit", () => {
		expect(ids("", BLOCKS)).toEqual(BLOCKS.map((b) => b.id));
		expect(ids("lens", BLOCKS)).toEqual(["nuspace.lens", "nuspace.page_lens"]);
		// The title's start, then a word's start, then what it is about.
		expect(ids("p", BLOCKS)).toEqual(["nuspace.markdown", "nuspace.program", "nuspace.page_lens"]);
		expect(ids("whole", BLOCKS)).toEqual(["nuspace.lens"]);
		expect(ids("zzz", BLOCKS)).toEqual([]);
	});

	it("match a name past its package only", () => {
		expect(ids("page_", BLOCKS)).toEqual(["nuspace.page_lens"]);
		expect(ids("nuspace", BLOCKS)).toEqual([]);
	});

	it("light a word's start before an earlier hit inside a word", () => {
		expect(menuMatch("le", "Sole lens")).toEqual([5, 7]);
		expect(menuMatch("ole", "Sole lens")).toEqual([1, 4]);
		expect(menuMatch("x", "Sole lens")).toBeNull();
		expect(menuMatch("", "Sole lens")).toBeNull();
	});
});

describe("the packages of a menu", () => {
	it("put nuspace untitled on top, the rest folded, but the one the lit row is in", () => {
		expect(shape("")).toEqual([
			[null, 2, true],
			["demos", 2, false],
			["logs", 1, false],
		]);
		expect(shape("", "demos.mnist")).toEqual([
			[null, 2, true],
			["demos", 2, true],
			["logs", 1, false],
		]);
	});

	it("all open on a query, nuspace still first, then the best match", () => {
		expect(shape("l")).toEqual([
			[null, 1, true],
			["logs", 1, true],
		]);
		expect(shape("m")).toEqual([["demos", 2, true]]);
	});

	it("have no title when there is one", () => {
		expect(menuPackages("", [recipe("space.a", "A")])[0].titled).toBe(false);
	});
});
