// A plane's width across the wire: the UI says `doc`, the server still says
// `page`, and both read back as `doc`.

import { describe, expect, it } from "vitest";
import { coerceMeta, widthFromWire, widthToWire } from "./types";

describe("plane width on the wire", () => {
	it("reads the server's page, and anything unknown, as doc", () => {
		expect(widthFromWire("page")).toBe("doc");
		expect(widthFromWire("doc")).toBe("doc");
		expect(widthFromWire("board")).toBe("board");
		expect(widthFromWire("wide")).toBe("doc");
		expect(coerceMeta({ width: "page" }).width).toBe("doc");
	});

	it("sends doc as page and the others as they are", () => {
		expect(widthToWire("doc")).toBe("page");
		expect(widthToWire("full")).toBe("full");
	});
});
