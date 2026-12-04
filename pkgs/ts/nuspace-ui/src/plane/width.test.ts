// A plane's width across the wire: doc, board or full on both sides, and
// anything else (the old `page` among them) read as doc.

import { describe, expect, it } from "vitest";
import { coerceMeta } from "./types";

describe("plane width on the wire", () => {
	it("reads doc, board and full as they are, and anything unknown as doc", () => {
		expect(coerceMeta({ width: "doc" }).width).toBe("doc");
		expect(coerceMeta({ width: "board" }).width).toBe("board");
		expect(coerceMeta({ width: "full" }).width).toBe("full");
		expect(coerceMeta({ width: "page" }).width).toBe("doc");
		expect(coerceMeta({}).width).toBe("doc");
	});
});
