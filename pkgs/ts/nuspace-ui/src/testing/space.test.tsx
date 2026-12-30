// The contract, from the played server through the tree and back: what the
// window and the Pages are built on.

import { nodeAt, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { added, awaitAdded } from "../core/answers";
import "../core/lastRuns";
import { useRuns } from "../core/runs";
import {
	ARRANGEMENT,
	CELLS,
	emitPage,
	emitPages,
	emitSidebar,
	emitViewers,
	MEMBERSHIP,
	PAGE_ADDED,
	PAGES,
	ROOT,
	RUNS,
	register,
	SIDEBAR,
	TYPES,
	VIEWERS,
} from "../core/wire";
import { block, openSpace, page, type Space } from "./space";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

register(TYPES.sidebar, { handlers: { [PAGE_ADDED]: added } });
register(TYPES.pageRun, { handlers: { [MEMBERSHIP.added]: added } });

let space: Space;

const props = (path: string[]) => nodeAt(path)?.props ?? {};
const link = (cell: string) => ({ cell, params: {} });
const at = (id: string) => space.at(id) as string[];
const rows = () =>
	(props(at("growth"))[ARRANGEMENT.rows] as { block: string }[]).map((r) => r.block);

beforeEach(() => {
	space = openSpace({
		cells: [
			page("growth"),
			page("release", "growth"),
			page("plan"),
			block("goals", "growth"),
			block("signups", "growth"),
		],
		opens: ["growth"],
	});
});

afterEach(() => space.close());

describe("the tab", () => {
	it("has open what the browser says, with those above it unfolded", () => {
		emitViewers("viewers.open", { cells: ["release", "plan", "nope"].map(link) });
		expect(at("growth")).not.toBeNull();
		space.answer();
		expect(space.at("growth")).toBeNull();
		expect(space.at("goals")).toBeNull();
		expect(props(VIEWERS)).toEqual({ missing: ["nope"] });
		expect(props(SIDEBAR)).toEqual({ unfolded: ["growth"] });
		expect(props(CELLS)["in/growth"]).toEqual({
			cells: ["release", "goals", "signups"],
			more: false,
		});
		expect(props(at("release")).trail).toEqual([
			{ id: "growth", name: "growth", icon: "", kind: "page", spec: "nuspace.page" },
		]);

		// Another order, and one more: those that were there go on.
		const before = [at("release"), at("plan")];
		emitViewers("viewers.open", { cells: ["plan", "growth", "release"].map(link) });
		space.answer();
		expect([at("release"), at("plan")]).toEqual(before);
		expect(props(at("growth"))[ARRANGEMENT.rows]).toHaveLength(2);
	});

	it("folds only once it answers", () => {
		emitSidebar("cell.fold", { cell: "growth", open: true });
		expect(props(SIDEBAR).unfolded).toEqual([]);
		space.answer();
		expect(props(CELLS)["cell/release"]).toMatchObject({ kind: "page", inside: false });
		emitSidebar("cell.fold", { cell: "growth", open: false });
		space.answer();
		expect(props(SIDEBAR).unfolded).toEqual([]);
		expect(props(CELLS)["in/growth"]).toBeNull();
	});

	it("answers who adds a page, with its id or an error", () => {
		const got: string[] = [];
		const add = (recipe: string) =>
			emitSidebar("page.add", { token: awaitAdded((id) => got.push(id)), recipe, parent: ROOT });
		add("nuspace.page");
		add("nuspace.none");
		space.answer();
		expect(got).toHaveLength(2);
		expect(props(CELLS)[`in/${ROOT}`]).toMatchObject({ cells: ["growth", "plan", got[0]] });
		expect(got[1]).toBe("");
	});
});

describe("the last runs", () => {
	const last = (cell: string) => props([...RUNS, cell]);

	it("keep what is newer, whatever comes first", () => {
		space.ran("goals", { began: 5 });
		// Read before it began, and told after.
		space.ran("goals", { state: "failed", began: 3, ended: 4, error: "boom" });
		expect(last("goals")).toMatchObject({ state: "going", began: 5 });
		space.ran("goals", { state: "failed", began: 5, ended: 6, error: "boom" });
		// The same Run, as it was before it ended.
		space.ran("goals", { began: 5 });
		expect(last("goals")).toMatchObject({ state: "failed", ended: 6 });
		// Its next Run says all of it anew.
		space.ran("goals", { began: 7 });
		expect(last("goals")).toEqual({ state: "going", began: 7, ended: null, error: "" });
		// Also of one that is listed nowhere.
		space.ran("elsewhere", { state: "failed", began: 1, ended: 2 });
		expect(last("elsewhere").state).toBe("failed");
	});
});

describe("a page", () => {
	const add = (after: string | null, then: (id: string) => void) =>
		emitPage(at("growth"), MEMBERSHIP.add, {
			token: awaitAdded(then),
			recipe: "nuspace.markdown",
			at: after ? { after } : { before: rows()[0] },
		});

	it("puts a block where it was asked for once it has answered, and takes it off", () => {
		let first = "";
		let there: string[] = [];
		add("goals", (id) => {
			first = id;
			there = rows();
		});
		space.answer();
		expect(there).toEqual(["goals", "signups"]);
		expect(rows()).toEqual(["goals", first, "signups"]);
		let top = "";
		add(null, (id) => {
			top = id;
		});
		space.answer();
		expect(rows()).toEqual([top, "goals", first, "signups"]);

		const gone = at(first);
		emitPage(at("growth"), MEMBERSHIP.remove, { blocks: [first, "goals"] });
		space.answer();
		expect(rows()).toEqual([top, "signups"]);
		expect(nodeAt(gone)).toBeNull();
	});

	it("drops what failed drew, and draws again on a restart", () => {
		space.run("goals", "failed", "boom");
		expect(props(at("goals"))).toMatchObject({ cell: "goals", state: "failed", error: "boom" });
		expect(nodeAt([...at("goals"), "text"])).toBeNull();
		emitPage(at("growth"), "block.restart", { block: "goals" });
		space.answer();
		expect(props([...at("goals"), "text"]).value).toBe("goals");

		space.run("growth", "failed", "no page");
		expect(props(at("growth"))[ARRANGEMENT.rows]).toBeUndefined();
		emitPages("page.restart", { page: "growth" });
		space.answer();
		expect(rows()).toEqual(["goals", "signups"]);
		expect(nodeAt(PAGES)?.children.size).toBe(1);
	});
});

describe("useRuns", () => {
	let host: HTMLDivElement;
	let root: Root;
	let runs: ReadonlyMap<string, string>;
	function Probe() {
		runs = useRuns(at("growth"));
		return null;
	}

	beforeEach(() => {
		host = document.createElement("div");
		root = createRoot(host);
	});
	afterEach(() => act(() => root.unmount()));

	it("follows a block to its next run, and leaves out a node without a cell", () => {
		act(() => root.render(<Probe />));
		const before = runs.get("goals");
		act(() => {
			tree.write([...at("growth").map((s): [string] => [s]), ["late"]]);
			emitPage(at("growth"), "block.restart", { block: "goals" });
			space.answer();
		});
		expect([...runs.keys()].sort()).toEqual(["goals", "signups"]);
		expect(runs.get("goals")).not.toBe(before);
		expect(runs.get("goals")).toBe(at("goals").at(-1));
	});
});
