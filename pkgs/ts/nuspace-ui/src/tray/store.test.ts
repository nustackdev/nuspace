// The store across the windows of a browser: what another one writes comes in by
// the storage event.

import { expect, it } from "vitest";
import { addTray, NO_TRAYS } from "./model";
import { getTrays } from "./store";

const written = (newValue: string | null, key: string | null = "nuspace.trays") =>
	window.dispatchEvent(new StorageEvent("storage", { key, newValue }));

it("takes what another window writes, and is empty once all is cleared", () => {
	written(JSON.stringify(addTray(NO_TRAYS, { cell: "a", params: { q: "1" } })));
	expect(getTrays()).toMatchObject({ order: ["a"], params: { a: { q: "1" } } });
	written("[]", "nuspace.theme");
	expect(getTrays().order).toEqual(["a"]);
	written(null, null);
	expect(getTrays().order).toEqual([]);
});
