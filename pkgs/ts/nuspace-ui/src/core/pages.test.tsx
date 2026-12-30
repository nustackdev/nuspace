// Asking for the Pages a Cell can go to, afresh each time.

import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import { block, openSpace, page, type Space } from "../testing/space";
import { usePages } from "./pages";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let root: Root;
let space: Space;
let now: ReturnType<typeof usePages>;

function Asks({ cell }: { cell: string | null }) {
	now = usePages(cell);
	return null;
}
const ask = (cell: string | null) => act(() => root.render(<Asks cell={cell} />));

beforeEach(() => {
	space = openSpace({ cells: [page("p"), page("q"), block("a", "p")] });
	root = createRoot(document.createElement("div"));
});
afterEach(() => {
	act(() => root.unmount());
	space.close();
});

it("asks each time it opens, for the cell that is to go", () => {
	ask("a");
	expect(now.pages).toBeNull();
	act(() => space.answer());
	expect(now.pages?.map((p) => p.id)).toEqual(["q"]);
	ask(null);
	act(() => space.add(page("r")));
	ask("a");
	expect(now.pages).toBeNull();
	act(() => space.answer());
	expect(now.pages?.map((p) => p.id)).toEqual(["q", "r"]);
	expect(space.heard.map((h) => h.cell)).toEqual(["a", "a"]);
});
