// The tray store across browser tabs: another tab's write lands here through
// the storage event, and a cleared storage empties the tray.

import { describe, expect, it } from "vitest";
import { addTray, NO_TRAYS, serializeTrays } from "./model";
import { getTrays } from "./store";

const KEY = "nuspace.tray";

function written(value: string | null, key: string | null = KEY): void {
	window.dispatchEvent(new StorageEvent("storage", { key, newValue: value }));
}

describe("tray store", () => {
	it("takes another tab's tray as its own", () => {
		const there = addTray(NO_TRAYS, { plane: "a", params: { q: "1" } });
		written(serializeTrays(there));
		expect(getTrays().order).toEqual(["a"]);
		expect(getTrays().params).toEqual({ a: { q: "1" } });
	});

	it("ignores another key and empties on a cleared storage", () => {
		written(serializeTrays(addTray(NO_TRAYS, { plane: "b", params: {} })));
		written("[]", "nuspace.theme");
		expect(getTrays().order).toEqual(["b"]);
		written(null, null);
		expect(getTrays().order).toEqual([]);
	});
});
