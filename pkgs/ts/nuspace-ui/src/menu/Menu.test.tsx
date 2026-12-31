// The menu of Recipes under a field of its own, as the Add page window has it:
// what it draws, and what the keys and the pointer do. jsdom lays nothing out,
// so what scrolls is only asked for here.

import { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Recipe } from "../core/wire";
import { Menu } from "./Menu";
import { OPENED, useMenu } from "./useMenu";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
};
Element.prototype.scrollIntoView ??= () => {};

const recipe = (id: string, title: string, group = "", more: Partial<Recipe> = {}): Recipe => ({
	...{ id, title, group, icon: "", about: `About ${title}.`, docs: "", args: [], writes: "" },
	...{ is_page: false, is_block: true, ...more },
});

const RECIPES = [
	recipe("nuspace.prose", "Prose", "text", {
		docs: "First ``code``,\nstill first.\n\nSecond.",
		args: [
			{ name: "source", type: "str", default: null, required: true },
			{ name: "label", type: "str", default: "''", required: false },
			{ name: "target", type: "str", default: null, required: false },
			{ name: "bare", type: "", default: "1", required: false },
		],
	}),
	recipe("nuspace.image", "Image", "media"),
	recipe("nuspace.video", "Video", "media"),
	recipe("nuspace.slider", "Slider", "inputs"),
	recipe("nuspace.clock", "Clock"),
];

let host: HTMLDivElement;
let root: Root;
const picked = vi.fn();
const closed = vi.fn();

function Searched({ recipes }: { recipes: Recipe[] }) {
	const [state, setState] = useState(OPENED);
	const model = useMenu(recipes, state, (next) => setState((s) => ({ ...s, ...next })), {
		onPick: (r) => picked(r.id),
		onClose: closed,
	});
	return (
		<>
			<input
				{...model.field}
				value={model.query}
				onChange={(e) => model.type(e.currentTarget.value)}
				onKeyDown={model.onKey}
			/>
			<Menu what="block" model={model} />
		</>
	);
}

const open = (recipes = RECIPES) => act(() => root.render(<Searched recipes={recipes} />));
const field = () => host.querySelector("input") as HTMLInputElement;
const rows = () => [...host.querySelectorAll<HTMLElement>('[role="option"]')];
const titles = () => rows().map((r) => r.textContent);
const lit = () => host.querySelector('[aria-selected="true"]')?.textContent;
const groups = () => [...host.querySelectorAll<HTMLElement>('[aria-label="Groups"] button')];
const group = () => host.querySelector('[aria-pressed="true"]')?.textContent;
const status = () => host.querySelector('[role="status"]')?.textContent;

/** Press a key in the field. True when the menu took it. */
const press = (key: string, more: KeyboardEventInit = {}) => {
	const e = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...more });
	act(() => void field().dispatchEvent(e));
	return e.defaultPrevented;
};
const type = (value: string) =>
	act(() => {
		Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field(), value);
		field().dispatchEvent(new Event("input", { bubbles: true }));
	});
const move = (el: HTMLElement, clientX: number, clientY: number) =>
	act(
		() => void el.dispatchEvent(new MouseEvent("pointermove", { bubbles: true, clientX, clientY })),
	);

beforeEach(() => {
	vi.clearAllMocks();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	vi.useRealTimers();
});

describe("the right side", () => {
	it("says all there is of the lit one", () => {
		open();
		const text = (q: string) => [...host.querySelectorAll(q)].map((el) => el.textContent);
		expect(text("p").slice(0, 3)).toEqual(["About Prose.", "First code,\nstill first.", "Second."]);
		expect(text("code")).toEqual(["code"]);
		expect(text("dt")).toEqual(["source", "label", "target", "bare"]);
		expect(text("dd")).toEqual(["str, required", "str = ''", "str", "= 1"]);
		expect(host.textContent).toContain("Grouptext");
	});

	it("leaves out the docs and the group of one with none, and says it takes nothing", () => {
		open([recipe("nuspace.clock", "Clock")]);
		expect(host.textContent).toContain("ArgumentsNone");
		expect(host.textContent).not.toContain("Group");
	});
});

describe("the keys", () => {
	it("step round either end, and add the lit one", () => {
		open();
		expect(lit()).toBe("Prose");
		press("ArrowUp");
		expect(lit()).toBe("Clock");
		press("ArrowDown");
		press("ArrowDown");
		expect(lit()).toBe("Image");
		expect(field().getAttribute("aria-activedescendant")).toBe(rows()[1].id);
		press("PageUp");
		expect(lit()).toBe("Prose");
		press("PageDown");
		press("Enter");
		expect(picked).toHaveBeenCalledWith("nuspace.image");
		press("Escape");
		expect(closed).toHaveBeenCalledOnce();
	});

	it("go through the groups with Tab, past those with nothing for what is typed", () => {
		open();
		expect(groups().map((g) => g.textContent)).toEqual(["All", "text", "media", "inputs"]);
		press("ArrowDown");
		press("Tab");
		press("Tab");
		expect([group(), lit(), titles()]).toEqual(["media", "Image", ["Image", "Video"]]);
		expect(status()).toBe("2 blocks, media");
		press("Tab", { shiftKey: true });
		press("Tab", { shiftKey: true });
		press("Tab", { shiftKey: true });
		expect(group()).toBe("inputs");
		type("prose");
		press("Tab");
		press("Tab");
		expect(group()).toBe("text");
		press("Tab");
		expect(group()).toBe("All");
	});

	it("leave Tab to the browser with no groups, and what is held with Ctrl, Cmd or Alt", () => {
		open([recipe("nuspace.clock", "Clock"), recipe("nuspace.other", "Other")]);
		expect(groups()).toEqual([]);
		expect(host.textContent).not.toContain("Next group");
		expect(press("Tab")).toBe(false);
		for (const held of ["ctrlKey", "metaKey", "altKey"])
			expect(press("ArrowDown", { [held]: true })).toBe(false);
		expect(press("Enter", { isComposing: true })).toBe(false);
		expect(lit()).toBe("Clock");
		expect(picked).not.toHaveBeenCalled();
	});

	it("scroll the right side with Shift, and the lit one stays", () => {
		open();
		const scrollBy = vi.fn();
		const side = host.querySelector("dl")?.closest('[data-slot="scroll-area-viewport"]') as Element;
		side.scrollBy = scrollBy;
		press("ArrowDown", { shiftKey: true });
		expect(scrollBy).toHaveBeenCalledWith({ top: 48 });
		expect(lit()).toBe("Prose");
	});
});

describe("what is typed", () => {
	it("lights the first match, and keeps the group", () => {
		open();
		press("ArrowDown");
		type("i");
		expect(titles()).toEqual(["Imagenuspace", "Videonuspace", "Slidernuspace"]);
		expect(lit()).toBe("Imagenuspace");
		act(() => groups()[2].click());
		type("vid");
		expect([group(), titles()]).toEqual(["media", ["Videonuspace"]]);
		expect(host.querySelector("mark")?.textContent).toBe("Vid");
		type("slid");
		expect(host.textContent).toContain("Not in media");
		press("Enter");
		expect(picked).toHaveBeenCalledWith("nuspace.slider");
	});

	it("says when nothing matches, or when there is nothing at all", () => {
		open();
		type("zebra");
		expect(host.textContent).toContain("Nothing matches “zebra”");
		expect(status()).toBe("0 blocks");
		press("ArrowDown");
		press("Enter");
		expect(picked).not.toHaveBeenCalled();
		type("");
		open([]);
		expect(host.textContent).toContain("Nothing to add");
	});
});

describe("the pointer", () => {
	it("lights the row it moves on, never one that comes under it as it rests", () => {
		open();
		move(rows()[1], 10, 40);
		expect(lit()).toBe("Prose");
		move(rows()[1], 10, 41);
		expect(lit()).toBe("Image");
		// The list scrolled, and browsers send a move for that too.
		move(rows()[3], 10, 41);
		expect(lit()).toBe("Image");
		act(() => rows()[3].click());
		expect(picked).toHaveBeenCalledWith("nuspace.slider");
	});

	it("crosses rows on its way to the right side, and lights one it rests on", () => {
		vi.useFakeTimers();
		open();
		move(rows()[0], 10, 10);
		move(rows()[1], 30, 20);
		move(rows()[2], 50, 30);
		expect(lit()).toBe("Prose");
		act(() => vi.advanceTimersByTime(120));
		expect(lit()).toBe("Video");
	});
});
