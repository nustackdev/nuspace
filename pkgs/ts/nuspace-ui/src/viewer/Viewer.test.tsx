// A Viewer on its own, against the played server (../testing/space.ts), with
// nothing around it that would say where it sits.

import { TooltipProvider } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../cell/Cell";
import { register } from "../core/wire";
import { openSpace, page, plain, type Space } from "../testing/space";
import { Viewer } from "./Viewer";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

register("PageRun", { component: ({ path }) => <div data-testid="page">{path.join("/")}</div> });

let host: HTMLDivElement;
let root: Root;
let space: Space;
const close = vi.fn();

const viewers = () => [...host.querySelectorAll("section")] as HTMLElement[];
const drawn = (at: HTMLElement) => at.querySelector('[data-testid="page"], h1')?.textContent;
const closes = (at: HTMLElement) =>
	[...at.querySelectorAll("button")].filter(
		(b) => b.getAttribute("aria-label") === "Close" || b.textContent === "Close",
	);

beforeEach(() => {
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	act(() => {
		space = openSpace({
			cells: [page("growth"), page("release", "growth"), plain("team")],
			opens: ["growth", "release", "team"],
		});
		root.render(
			<TooltipProvider>
				<Viewer cell="growth" header />
				<Viewer cell="release" header onClose={close} />
				<Viewer cell="team" />
			</TooltipProvider>,
		);
	});
});

afterEach(() => {
	act(() => root.unmount());
	act(() => space.close());
	host.remove();
	close.mockClear();
});

it("draws some at once, each at its place, with a header and a close only when given them", () => {
	const [growth, release, team] = viewers();
	expect(drawn(growth)).toBe(space.at("growth")?.join("/"));
	expect(drawn(release)).toBe(space.at("release")?.join("/"));
	expect(drawn(team)).toBe("team");
	expect(release.querySelector("header")?.textContent).toBe("growthrelease");
	expect(team.querySelector("header")).toBeNull();
	expect(viewers().map((at) => closes(at).length)).toEqual([0, 1, 0]);
	act(() => closes(release)[0].click());
	expect(close).toHaveBeenCalledOnce();
});

it("follows a cell that turns into a page, one that fails, and one that is taken out", () => {
	const [growth, release, team] = viewers();
	const before = drawn(growth);
	act(() => {
		Object.assign(space.cells.find((c) => c.id === "team") ?? {}, { spec: "nuspace.page" });
		space.classify("team", ["page"]);
	});
	expect(drawn(team)).toBe(space.at("team")?.join("/"));
	act(() => space.run("team", "failed", "boom"));
	expect(team.querySelector('[role="alert"]')?.textContent).toContain("boom");

	act(() => space.detach("release"));
	expect(release.textContent).toContain("Nothing is at this address");
	// The one in its header, and the way on.
	expect(closes(release)).toHaveLength(2);
	expect(release.querySelector("a[href='/']")).toBeNull();
	act(() => space.add(page("release", "growth")));
	expect(drawn(release)).toBe(space.at("release")?.join("/"));
	expect(drawn(growth)).toBe(before);
});
