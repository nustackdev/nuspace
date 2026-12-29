import { describe, expect, it } from "vitest";
import { nodeGricon, RECIPE_ICON, seedOf, shuffleGricon } from "./parse";

describe("node gricon", () => {
	it("seeds a node by its id's 6-char tail", () => {
		expect(nodeGricon("quiet-breeze-k3Xa9P")).toBe("gricon:k3Xa9P");
		expect(nodeGricon("brave-otter-a1b2c3")).toBe("gricon:a1b2c3");
		expect(nodeGricon("root")).toBe("gricon:root");
		expect(nodeGricon("init")).toBe("gricon:init");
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
