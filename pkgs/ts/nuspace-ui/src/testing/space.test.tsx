// The contract, from the played server through the tree and back: what the
// window and the Pages are built on.

import { History, nodeAt, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { added, awaitAdded } from "../core/answers";
import { useRuns } from "../core/runs";
import {
	BLOCK_ADDED,
	emitPage,
	emitPages,
	emitSidebar,
	PAGE_ADDED,
	PAGES,
	ROOT,
	ROWS,
	register,
	SIDEBAR,
	SOLO,
} from "../core/wire";
import { block, openSpace, page, type Space } from "./space";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

register("Sidebar", { handlers: { [PAGE_ADDED]: added } });
register("PageRun", { handlers: { [BLOCK_ADDED]: added } });

let space: Space;

const props = (path: string[]) => nodeAt(path)?.props ?? {};
const at = (id: string) => space.at(id) as string[];
const rows = () => (props(at("growth"))[ROWS] as { block: string }[]).map((r) => r.block);

beforeEach(() => {
	window.history.replaceState(null, "", "/");
	space = openSpace({
		cells: [
			page("growth"),
			page("release", "growth"),
			page("plan"),
			block("goals", "growth"),
			block("signups", "growth"),
		],
	});
});

afterEach(() => space.close());

describe("the tab", () => {
	it("opens the first page, and the one an address names with those above it unfolded", () => {
		expect(props(SOLO)).toEqual({ page: "growth", missing: "" });
		expect(History.current().url).toBe("/c/growth");

		space.go("/c/@release?a=1");
		expect(props(SOLO).page).toBe("release");
		expect(History.current().url).toBe("/c/growth/release?a=1");
		expect(props(SIDEBAR)).toMatchObject({ unfolded: ["growth"], "in/growth": ["release"] });
		expect(space.at("goals")).toBeNull();
		expect(props(at("release")).trail).toEqual([{ id: "growth", name: "growth", icon: "" }]);

		space.go("/c/nowhere");
		expect(props(SOLO)).toEqual({ page: "", missing: "/c/nowhere" });
	});

	it("folds only once it answers", () => {
		emitSidebar("page.fold", { page: "growth", open: true });
		expect(props(SIDEBAR).unfolded).toEqual([]);
		space.answer();
		expect(props(SIDEBAR)["page/release"]).toEqual({ name: "release", icon: "" });
		emitSidebar("page.fold", { page: "growth", open: false });
		space.answer();
		expect(props(SIDEBAR)).toMatchObject({ unfolded: [], "in/growth": null });
	});

	it("answers who adds a page, with its id or an error", () => {
		const got: string[] = [];
		const add = (recipe: string) =>
			emitSidebar("page.add", { token: awaitAdded((id) => got.push(id)), recipe, parent: ROOT });
		add("nuspace.page");
		add("nuspace.none");
		space.answer();
		expect(got).toHaveLength(2);
		expect(props(SIDEBAR)[`in/${ROOT}`]).toEqual(["growth", "plan", got[0]]);
		expect(got[1]).toBe("");
	});
});

describe("a page", () => {
	const add = (after: string | null, then: (id: string) => void) =>
		emitPage(at("growth"), "membership.add", {
			token: awaitAdded(then),
			recipe: "nuspace.markdown",
			after,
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
		emitPage(at("growth"), "membership.remove", { blocks: [first, "goals"] });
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
		expect(props(at("growth"))[ROWS]).toBeUndefined();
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
