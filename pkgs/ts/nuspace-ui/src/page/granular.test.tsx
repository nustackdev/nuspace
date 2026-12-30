// What a change costs on the screen: one about a Block draws that Block and no
// other, never the Page, and a selection only the Blocks it names. Counted at
// the gutter, which a Block draws whenever it draws, and at the Page's read of
// its Blocks.

import { NodeView } from "@nustackdev/nu-ui";
import { TooltipProvider } from "@softstone/ui";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { PAGES } from "../core/wire";
import { block, openSpace, page, type Space } from "../testing/space";
import "./PageRun";
import { patchEditor } from "./state";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

const drawn = vi.hoisted(() => ({ blocks: new Set<string>(), pages: 0 }));

vi.mock("./Gutter", async (load) => {
	const real = await load<typeof import("./Gutter")>();
	return {
		...real,
		LeftGutter: (props: Parameters<typeof real.LeftGutter>[0]) => {
			drawn.blocks.add(props.id);
			return real.LeftGutter(props);
		},
	};
});
vi.mock("./blocks", async (load) => {
	const real = await load<typeof import("./blocks")>();
	return {
		...real,
		useBlocks: (...args: Parameters<typeof real.useBlocks>) => {
			drawn.pages += 1;
			return real.useBlocks(...args);
		},
	};
});

let root: Root;
let space: Space;
const path = () => space.at("p") as string[];

beforeEach(() => {
	const host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	const many = Array.from({ length: 40 }, (_, nr) => block(`b${nr}`, "p"));
	space = openSpace({ cells: [page("p"), ...many], opens: ["p"] });
	act(() =>
		root.render(
			<TooltipProvider>
				<NodeView path={[...PAGES, path()[1]]} />
			</TooltipProvider>,
		),
	);
	drawn.blocks.clear();
	drawn.pages = 0;
});
afterEach(() => {
	act(() => root.unmount());
	space.close();
	document.body.replaceChildren();
});

it("draws the one block whose run ended", () => {
	act(() => space.run("b7", "ok"));
	expect([...drawn.blocks]).toEqual(["b7"]);
	expect(drawn.pages).toBe(0);
});

it("draws the one block whose run failed, which gets another node", () => {
	act(() => space.run("b7", "failed", "boom"));
	expect([...drawn.blocks]).toEqual(["b7"]);
});

it("draws none for a cell that is elsewhere", () => {
	act(() => space.ran("elsewhere", { state: "failed" }));
	expect([...drawn.blocks]).toEqual([]);
	expect(drawn.pages).toBe(0);
});

it("draws only the blocks that a selection names", () => {
	act(() => patchEditor(path(), { selected: ["b1", "b2"], anchor: "b1" }));
	expect([...drawn.blocks].sort()).toEqual(["b1", "b2"]);
});
