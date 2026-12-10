// The plane's own crumb in the pane header, rendered in jsdom: a click on the
// name renames it in place (Enter and blur commit, Escape cancels, Enter goes
// on into the plane), the icon opens the picker, parents show their icons,
// and a plane that takes no edits draws both plain.

import { TooltipProvider } from "@nustackdev/ui-kit";
import { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Crumb } from "../plane/types";
import { renameTo } from "./HeaderName";
import { PaneHeader } from "./PaneHeader";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;
const onRename = vi.fn();
const onIcon = vi.fn();
const onEnter = vi.fn();

const META = { editable: true, width: "doc" as const, icon: "lucide:cpu" };
const TRAIL: Crumb[] = [
	{ id: "top", title: "Top", icon: "emoji:📓" },
	{ id: "mid", title: "Mid", icon: "" },
];

function Header({ editable, name, naming }: { editable: boolean; name: string; naming: boolean }) {
	const [open, setOpen] = useState(naming);
	return (
		<PaneHeader
			planeId="p1"
			title={name || "Untitled"}
			name={name}
			trail={TRAIL}
			meta={META}
			onMeta={() => {}}
			focused
			{...(editable ? { onRename, onIcon, naming: open, onNaming: setOpen, onEnter } : {})}
		/>
	);
}

function render({ editable = true, name = "Notes", naming = false } = {}) {
	act(() => {
		root.render(
			<TooltipProvider>
				<Header editable={editable} name={name} naming={naming} />
			</TooltipProvider>,
		);
	});
}

const header = () => host.querySelector<HTMLElement>("[data-pane-header]") as HTMLElement;
const nameButton = () => host.querySelector<HTMLButtonElement>('button[aria-current="page"]');
const field = () => host.querySelector<HTMLInputElement>("input");

/** Type `text` into the open field, as React sees an input. */
function type(text: string) {
	const el = field();
	if (!el) throw new Error("no field");
	act(() => {
		const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
		set?.call(el, text);
		el.dispatchEvent(new Event("input", { bubbles: true }));
	});
}

const key = (k: string) =>
	act(() => {
		field()?.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true }));
	});

beforeEach(() => {
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	onRename.mockClear();
	onIcon.mockClear();
	onEnter.mockClear();
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
});

describe("renameTo", () => {
	it("is the typed name's slug, null for empty or unchanged", () => {
		expect(renameTo("  my notes ", "Notes")).toBe("my-notes");
		expect(renameTo("Notes", "Notes")).toBeNull();
		expect(renameTo(" ?! ", "Notes")).toBeNull();
		expect(renameTo("Fresh", "")).toBe("Fresh");
	});
});

describe("the header's own crumb", () => {
	it("renames on a click of the name: Enter commits, then goes on into the plane", () => {
		render();
		expect(header().draggable).toBe(true);
		act(() => nameButton()?.click());
		expect(field()?.value).toBe("Notes");
		// Editing, the header does not drag: selecting the text moves no pane.
		expect(header().draggable).toBe(false);
		type("Field notes");
		key("Enter");
		expect(onRename).toHaveBeenCalledWith("Field-notes");
		expect(onEnter).toHaveBeenCalledTimes(1);
		expect(field()).toBeNull();
		expect(header().draggable).toBe(true);
	});

	it("puts the name back on Escape, and a blur with no change renames nothing", () => {
		render();
		act(() => nameButton()?.click());
		type("Other");
		key("Escape");
		expect(field()).toBeNull();
		act(() => nameButton()?.click());
		act(() => field()?.blur());
		expect(onRename).not.toHaveBeenCalled();
		expect(onEnter).not.toHaveBeenCalled();
	});

	it("opens empty with the fallback as its placeholder for a plane with no name", () => {
		render({ name: "", naming: true });
		expect(field()?.value).toBe("");
		expect(field()?.placeholder).toBe("Untitled");
		expect(document.activeElement).toBe(field());
	});

	it("opens the icon picker from the plane's icon, a pick sends it", async () => {
		render();
		const button = host.querySelector<HTMLButtonElement>('button[aria-label="Change icon"]');
		expect(button?.querySelector("svg")).not.toBeNull();
		await act(async () => {
			button?.click();
			await new Promise((r) => setTimeout(r, 0));
		});
		const folder = [...document.body.querySelectorAll<HTMLButtonElement>("button")].find(
			(b) => b.getAttribute("aria-label") === "folder" || b.textContent === "folder",
		);
		act(() => folder?.click());
		expect(onIcon).toHaveBeenCalledWith("lucide:folder");
	});

	it("leads every crumb with its plane's icon", () => {
		render();
		const icons = host.querySelectorAll('[data-slot="breadcrumb-icon"]');
		expect(icons.length).toBe(3);
		expect(icons[0].textContent).toBe("📓");
		expect(icons[1].querySelector('[data-kind="gricon"]')).not.toBeNull();
	});

	it("draws the name and icon plain where the plane takes no edits", () => {
		render({ editable: false });
		expect(nameButton()).toBeNull();
		expect(host.querySelector('button[aria-label="Change icon"]')).toBeNull();
		expect(host.querySelector('span[aria-current="page"]')?.textContent).toBe("Notes");
		expect(host.querySelectorAll('[data-slot="breadcrumb-icon"]').length).toBe(3);
	});
});
