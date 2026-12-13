// The Add plane popup, rendered in jsdom: picking an entry sends the create
// and opens the new Plane: solo from the sidebar, as a link from a pane, as
// a desk's new last item from its empty slot. What it runs on is the server's business.

import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { follow } from "../core/open";
import { openItem, openPlane } from "../core/router";
import { dropOn } from "../desk/dnd";
import { created } from "../space/create";
import { send } from "../space/ref";
import { AddPlane } from "./AddPlane";
import { closeAddPlane, openAddPlane } from "./add";
import { ROOT_ID } from "./types";

vi.mock("../core/open", () => ({ follow: vi.fn() }));
vi.mock("../core/router", () => ({
	openPlane: vi.fn(),
	openItem: vi.fn(),
	knownDesks: () => ({ d1: { name: "Work", items: [{ id: "i1" }] } }),
}));
vi.mock("../desk/dnd", () => ({ dropOn: vi.fn() }));
vi.mock("../space/ref", () => ({ send: vi.fn() }));

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView ??= () => {};

const registered = [
	{
		name: "nuverse.empty",
		label: "Empty",
		group: "",
		icon: "",
		description: "An empty plane",
	},
	{ name: "nuverse.notes", label: "Notes", group: "Basics", icon: "", description: "" },
	{ name: "nuverse.jobs", label: "Jobs", group: "System", icon: "", description: "" },
	{
		name: "nuverse.runs",
		label: "Runs",
		group: "System",
		icon: "",
		description: "Live plane runs",
	},
];

let host: HTMLDivElement;
let root: Root;
const notify = vi.mocked(send);

beforeEach(() => {
	notify.mockClear();
	vi.mocked(openPlane).mockClear();
	vi.mocked(follow).mockClear();
	vi.mocked(openItem).mockClear();
	vi.mocked(dropOn).mockClear();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	act(() => root.render(<AddPlane registered={registered} reveal={() => {}} />));
});

afterEach(() => {
	act(() => closeAddPlane());
	act(() => root.unmount());
	host.remove();
});

const item = (label: string) =>
	[...document.querySelectorAll<HTMLElement>('[cmdk-item=""]')].find((i) =>
		i.textContent?.includes(label),
	);

describe("AddPlane", () => {
	it("sends the create for the entry picked and opens it solo", () => {
		act(() => openAddPlane({ parent: ROOT_ID }));
		act(() => item("Jobs")?.click());
		expect(notify).toHaveBeenCalledTimes(1);
		const [op, raw] = notify.mock.calls[0];
		const args = raw as { token: string };
		expect(op).toBe("create");
		expect(args).toEqual({
			token: expect.any(String),
			parent: ROOT_ID,
			kind: "plane",
			spec: "nuverse.jobs",
		});
		// Opened once the server answers with the id it made.
		expect(openPlane).not.toHaveBeenCalled();
		created(args.token, "calm-heron-x7y8z9", "calm-heron-x7y8z9");
		expect(openPlane).toHaveBeenCalledWith("calm-heron-x7y8z9");
		expect(follow).not.toHaveBeenCalled();
		expect(document.querySelector('[cmdk-item=""]')).toBeNull();
	});

	it("opens it from a pane as a link followed in that pane", () => {
		act(() => openAddPlane({ parent: "p1", pane: "p1" }));
		act(() => item("Jobs")?.click());
		const args = notify.mock.calls[0][1] as { token: string; parent: string };
		act(() => created(args.token, "made", "made"));
		expect(follow).toHaveBeenCalledWith({ plane: "made", params: {} }, "p1", undefined);
		expect(openPlane).not.toHaveBeenCalled();
	});

	it("opens it from a tray pane in that tray", () => {
		act(() => openAddPlane({ parent: "p1", pane: "p1", tray: true }));
		act(() => item("Jobs")?.click());
		const args = notify.mock.calls[0][1] as { token: string; parent: string };
		act(() => created(args.token, "made", "made"));
		expect(follow).toHaveBeenCalledWith({ plane: "made", params: {} }, "p1", true);
	});

	it("pins it at the end of the desk it was asked from, and opens that item", () => {
		act(() => openAddPlane({ parent: ROOT_ID, desk: "d1" }));
		act(() => item("Jobs")?.click());
		const args = notify.mock.calls[0][1] as { token: string; parent: string };
		expect(args.parent).toBe(ROOT_ID);
		act(() => created(args.token, "made", "made"));
		expect(dropOn).toHaveBeenCalledWith(
			{ kind: "plane", link: { plane: "made", params: {} } },
			{ kind: "end", desk: "d1" },
		);
		expect(openItem).toHaveBeenCalledWith("d1", "i1");
		expect(openPlane).not.toHaveBeenCalled();
	});

	it("puts nuverse's empty plane on top, made from its spec and with no name", () => {
		act(() => openAddPlane({ parent: ROOT_ID }));
		expect(document.querySelector('[cmdk-item=""]')?.getAttribute("data-value")).toBe(
			"nuverse.empty",
		);
		act(() => item("Empty")?.click());
		expect(notify).toHaveBeenCalledWith(
			"create",
			expect.objectContaining({ spec: "nuverse.empty", kind: "plane" }),
		);
	});

	it("has no empty row when the listing has no empty plane", () => {
		act(() => root.render(<AddPlane registered={registered.slice(1)} reveal={() => {}} />));
		act(() => openAddPlane({ parent: ROOT_ID }));
		expect(item("Empty")).toBeUndefined();
		expect(document.querySelector('[cmdk-item=""]')?.getAttribute("data-value")).toBe(
			"nuverse.notes",
		);
	});

	it("groups the Planes under their headings, in registry order", () => {
		act(() => openAddPlane({ parent: ROOT_ID }));
		const headings = [...document.querySelectorAll("[cmdk-group-heading]")].map(
			(h) => h.textContent,
		);
		expect(headings).toEqual(["Basics", "System"]);
	});

	it("keeps what the query matches, best first", () => {
		act(() => openAddPlane({ parent: ROOT_ID }));
		const input = document.querySelector<HTMLInputElement>("[cmdk-input]");
		if (!input) throw new Error("no input");
		act(() => {
			const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
			set?.call(input, "run");
			input.dispatchEvent(new Event("input", { bubbles: true }));
		});
		const items = [...document.querySelectorAll('[cmdk-item=""]')].map((i) =>
			i.getAttribute("data-value"),
		);
		expect(items).toEqual(["nuverse.runs"]);
	});

	it("folds the other packages, and the arrows open the one they step into", () => {
		act(() =>
			root.render(
				<AddPlane
					registered={[
						...registered,
						{ name: "nudemos.memes", label: "Memes", group: "", icon: "", description: "" },
					]}
					reveal={() => {}}
				/>,
			),
		);
		act(() => openAddPlane({ parent: ROOT_ID }));
		const shown = () =>
			[...document.querySelectorAll('[cmdk-item=""]')]
				.filter((i) => !i.closest("[hidden]"))
				.map((i) => i.getAttribute("data-value"));
		expect(shown()).toEqual(["nuverse.empty", "nuverse.notes", "nuverse.jobs", "nuverse.runs"]);
		const input = document.querySelector<HTMLInputElement>("[cmdk-input]");
		if (!input) throw new Error("no input");
		const press = (key: string) =>
			act(() => {
				input.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
			});
		// Up from the top wraps to the last row, in nudemos: it opens.
		press("ArrowUp");
		expect(shown()).toContain("nudemos.memes");
		press("ArrowUp");
		expect(shown()).not.toContain("nudemos.memes");
		press("ArrowDown");
		press("Enter");
		expect(notify).toHaveBeenCalledWith(
			"create",
			expect.objectContaining({ spec: "nudemos.memes" }),
		);
	});

	it("lights a package's first row on a click on its title", () => {
		act(() =>
			root.render(
				<AddPlane
					registered={[
						...registered,
						{ name: "nudemos.memes", label: "Memes", group: "", icon: "", description: "" },
					]}
					reveal={() => {}}
				/>,
			),
		);
		act(() => openAddPlane({ parent: ROOT_ID }));
		const title = [...document.querySelectorAll<HTMLElement>("[data-open]")].find((t) =>
			t.textContent?.includes("nudemos"),
		);
		act(() => title?.click());
		expect(title?.getAttribute("data-open")).toBe("true");
		expect(
			document.querySelector('[cmdk-item][data-selected="true"]')?.getAttribute("data-value"),
		).toBe("nudemos.memes");
		expect(notify).not.toHaveBeenCalled();
	});
});
