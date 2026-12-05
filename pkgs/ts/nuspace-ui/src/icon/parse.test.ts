import { describe, expect, it } from "vitest";
import { nodeGricon, seedOf, specGricon } from "./parse";

describe("node gricon", () => {
	it("seeds a node by its id's 6-char tail", () => {
		expect(nodeGricon("quiet-breeze-k3Xa9P")).toBe("gricon:k3Xa9P");
		expect(nodeGricon("brave-otter-a1b2c3")).toBe("gricon:a1b2c3");
		expect(nodeGricon("root")).toBe("gricon:root");
		expect(nodeGricon("init")).toBe("gricon:init");
	});

	it("seeds a spec by its whole name", () => {
		expect(specGricon("nuverse.web-page")).toBe("gricon:nuverse.web-page");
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
