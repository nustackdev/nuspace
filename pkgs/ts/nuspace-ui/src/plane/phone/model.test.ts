// The phone face's logic: what the add menu lists. Where Add cell adds a
// cell is the arrangement's (../base/writes.test.ts).

import { describe, expect, it } from "vitest";
import type { CellSpec } from "../base/types";
import { addCellGroups } from "./model";

const spec = (name: string, label = name): CellSpec => ({ name, label });

describe("addCellGroups", () => {
	it("lists the empty program first, nuverse untitled, other packages under their titles", () => {
		const groups = addCellGroups([
			spec("nudemos.memes", "Memes"),
			spec("nuverse.prose", "Prose"),
			spec("nuverse.code", "Code"),
		]);
		expect(groups.map((g) => g.title)).toEqual([null, null, "nudemos"]);
		const names = groups.map((g) => g.sections.flatMap((s) => s.items.map((i) => i.name)));
		expect(names).toEqual([[""], ["nuverse.prose", "nuverse.code"], ["nudemos.memes"]]);
	});

	it("keeps the empty program with no registered cells", () => {
		const groups = addCellGroups([]);
		expect(groups.flatMap((g) => g.sections.flatMap((s) => s.items.map((i) => i.label)))).toEqual([
			"Empty",
		]);
	});
});
