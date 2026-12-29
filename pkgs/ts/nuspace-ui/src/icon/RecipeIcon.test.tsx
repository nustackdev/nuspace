// A recipe's icon, rendered in jsdom: its own when it has one, a document when
// not, and the empty page's gricon shuffling every SHUFFLE_MS (still with
// reduced motion).

import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EMPTY_PAGE } from "./defaults";
import { RecipeIcon, SHUFFLE_MS } from "./RecipeIcon";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;

function render(recipe: string, icon: unknown) {
	act(() => root.render(<RecipeIcon recipe={recipe} icon={icon} />));
}

/** What is drawn: a gricon's markup, else the lucide svg's class. */
const drawn = () => {
	const mark = host.querySelector('[data-kind="gricon"]');
	if (mark) return `gricon ${mark.innerHTML}`;
	return host.querySelector("svg")?.getAttribute("class") ?? "";
};

function reduceMotion(on: boolean) {
	window.matchMedia = vi
		.fn()
		.mockReturnValue({ matches: on }) as unknown as typeof window.matchMedia;
}

beforeEach(() => {
	vi.useFakeTimers();
	reduceMotion(false);
	host = document.createElement("div");
	document.body.appendChild(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	vi.useRealTimers();
});

describe("recipe icon", () => {
	it("draws its own icon when it has one", () => {
		render("nuspace.jobs", "lucide:briefcase");
		expect(drawn()).toContain("briefcase");
	});

	it("draws a document when it has none", () => {
		render("nuspace.notes", "");
		expect(drawn()).toContain("file-text");
	});

	it("shuffles the empty page's gricon every SHUFFLE_MS", () => {
		render(EMPTY_PAGE, "lucide:file-text");
		const first = drawn();
		expect(first).toMatch(/^gricon /);
		act(() => vi.advanceTimersByTime(SHUFFLE_MS));
		const second = drawn();
		expect(second).toMatch(/^gricon /);
		expect(second).not.toBe(first);
	});

	it("keeps the empty page's own icon, still, with reduced motion", () => {
		reduceMotion(true);
		render(EMPTY_PAGE, "lucide:file-text");
		expect(drawn()).toContain("file-text");
		act(() => vi.advanceTimersByTime(SHUFFLE_MS * 3));
		expect(drawn()).toContain("file-text");
	});
});
