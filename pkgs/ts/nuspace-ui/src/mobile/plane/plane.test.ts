// The plane screen's logic: what a cell's options offer, where Add cell adds
// a cell, and what the add sheet lists.

import { describe, expect, it, vi } from "vitest";
import { created } from "../../plane/create";
import { inReadingOrder } from "../../plane/layout/model";
import { type CellSpec, emptyLayout, type Layout, type LayoutRow } from "../../plane/types";
import { addCellGroups, appendCell, appendRows, cellActions, planeInfoActions } from "./model";

const inBody = (rows: LayoutRow[]): Layout => ({ ...emptyLayout(), body: rows });

const spec = (name: string, label = name): CellSpec => ({ name, label });

describe("cellActions", () => {
	it("offers delete only where the plane can be written", () => {
		expect(cellActions(true)).toEqual(["restart", "copy", "source", "move", "delete"]);
		expect(cellActions(false)).toEqual(["restart", "copy", "source"]);
	});
});

describe("planeInfoActions", () => {
	it("drops restart and Edit cells on a plane the inspector draws", () => {
		expect(planeInfoActions(false, true)).toEqual([
			"restart",
			"delete",
			"rename",
			"icon",
			"inside",
			"edit",
		]);
		expect(planeInfoActions(false, true, true)).toEqual(["delete", "rename", "icon", "inside"]);
	});
});

describe("appendRows", () => {
	const strip: LayoutRow = {
		kind: "strip",
		columns: [
			{ share: 0.5, cells: ["b", "c"] },
			{ share: 0.5, cells: ["d"] },
		],
	};

	it("adds the cell as its own last row, after a strip too", () => {
		const rows = appendRows(inBody([{ kind: "cell", cell: "a" }, strip]), "n");
		expect(rows).toEqual(inBody([{ kind: "cell", cell: "a" }, strip, { kind: "cell", cell: "n" }]));
		expect(
			inReadingOrder([{ id: "n" }, { id: "d" }, { id: "a" }, { id: "b" }, { id: "c" }], rows),
		).toEqual(["a", "b", "c", "d", "n"].map((id) => ({ id })));
	});

	it("starts an empty plane", () => {
		expect(appendRows(inBody([]), "n")).toEqual(inBody([{ kind: "cell", cell: "n" }]));
	});
});

describe("appendCell", () => {
	it("sends one create with its token last, and hears the made id once", () => {
		const sent: { op: string; args: { token: string; name: string; layout: Layout } }[] = [];
		const notify = ((op: string, args: never) => sent.push({ op, args })) as never;
		const layout = inBody([{ kind: "cell", cell: "a" }]);
		const then = vi.fn();
		appendCell(notify, layout, "nuverse.prose", then);
		expect(sent).toHaveLength(1);
		expect(sent[0].op).toBe("cell.create");
		const token = sent[0].args.token;
		expect(sent[0].args).toEqual({
			token,
			name: "nuverse.prose",
			layout: inBody([
				{ kind: "cell", cell: "a" },
				{ kind: "cell", cell: token },
			]),
		});
		created(token, "brave-otter-a1b2c3", "brave-otter-a1b2c3");
		created(token, "brave-otter-a1b2c3", "brave-otter-a1b2c3");
		expect(then).toHaveBeenCalledExactlyOnceWith("brave-otter-a1b2c3", "brave-otter-a1b2c3");
	});
});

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
