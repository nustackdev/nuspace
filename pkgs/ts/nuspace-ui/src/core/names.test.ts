import { describe, expect, it } from "vitest";
import { slugName } from "./names";

describe("slugName", () => {
	it("turns spaces to dashes and drops what a name cannot hold", () => {
		expect(slugName("  My first page ")).toBe("My-first-page");
		expect(slugName("a/b~c!d")).toBe("abcd");
		expect(slugName(".hidden_v1.2")).toBe(".hidden_v1.2");
	});

	it("gives nothing usable as empty", () => {
		expect(slugName("   ")).toBe("");
		expect(slugName("!!!")).toBe("");
		expect(slugName(".")).toBe("");
		expect(slugName("..")).toBe("");
	});
});
