import { describe, expect, it } from "vitest";
import type { Look, Recipe } from "../core/wire";
import { cellIcon, RECIPE_ICON, seedOf, shuffleGricon } from "./defaults";

describe("the icon of a cell with none", () => {
	const recipes = [
		{ id: "nuspace.table", icon: "lucide:table" },
		{ id: "space.bare", icon: "" },
	];
	const icon = (kind: string, spec: string) =>
		cellIcon({ name: "", icon: "", kind, spec } as Look, "calm-k3Xa9P", recipes as Recipe[]);

	it("goes by its kind, and for a block by the recipe of its spec", () => {
		expect(icon("page", "nuspace.page")).toBe("gricon:k3Xa9P");
		expect(icon("block", "nuspace.table")).toBe("lucide:table");
		for (const spec of ["space.bare", "gone.spec"]) expect(icon("block", spec)).toBe("lucide:box");
		expect(icon("job", "nuspace.table")).toBe("lucide:box");
		expect(icon("folder", "")).toBe("lucide:folder");
	});

	it("gives a recipe without an icon a document", () => {
		expect(RECIPE_ICON).toBe("lucide:file-text");
	});

	it("shuffles the empty page over a bounded set of seeds", () => {
		expect(shuffleGricon(3)).toBe("gricon:empty-3");
		expect(shuffleGricon(67)).toBe(shuffleGricon(3));
	});
});

describe("seedOf", () => {
	it("takes the part after the last _ or -", () => {
		expect(seedOf("quiet-breeze-k3Xa9P")).toBe("k3Xa9P");
		expect(seedOf("a_b-c")).toBe("c");
		expect(seedOf("root")).toBe("root");
		expect(seedOf("x-")).toBe("x-");
	});
});
