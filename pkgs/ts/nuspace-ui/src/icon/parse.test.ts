import { describe, expect, it } from "vitest";
import { nodeIcon, seedOf, specIcon } from "./parse";

describe("node icon", () => {
	it("shows the node's own icon when it reads", () => {
		expect(nodeIcon("emoji:🌱", "p_1")).toEqual({ kind: "emoji", char: "🌱" });
		expect(nodeIcon("lucide:cpu", "p_1")).toEqual({ kind: "lucide", name: "cpu" });
		expect(nodeIcon("hash", "p_1")).toEqual({ kind: "lucide", name: "hash" });
		expect(nodeIcon("FileText", "p_1")).toEqual({ kind: "lucide", name: "file-text" });
		expect(nodeIcon("gricon:abc", "p_1")).toEqual({ kind: "gricon", seed: "abc" });
	});

	it("falls back to the gricon of its id tail", () => {
		expect(nodeIcon("", "p_7f2a")).toEqual({ kind: "gricon", seed: "7f2a" });
		expect(nodeIcon(undefined, "c_9")).toEqual({ kind: "gricon", seed: "9" });
		expect(nodeIcon("lucide:gone", "quiet-breeze-k3Xa9P")).toEqual({
			kind: "gricon",
			seed: "k3Xa9P",
		});
	});

	it("seeds a spec by its whole name", () => {
		expect(specIcon("", "nuverse.web-page")).toEqual({ kind: "gricon", seed: "nuverse.web-page" });
		expect(specIcon("lucide:cpu", "x")).toEqual({ kind: "lucide", name: "cpu" });
	});
});

describe("seedOf", () => {
	it("takes the part after the last _ or -", () => {
		expect(seedOf("p_7f2a")).toBe("7f2a");
		expect(seedOf("c_a_b")).toBe("b");
		expect(seedOf("quiet-breeze-k3Xa9P")).toBe("k3Xa9P");
		expect(seedOf("root")).toBe("root");
		expect(seedOf("p_")).toBe("p_");
	});
});
