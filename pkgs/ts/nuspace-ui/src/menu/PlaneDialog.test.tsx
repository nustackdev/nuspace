// The plane dialog, rendered in jsdom: it opens on the name or on the picker
// (and the picker keeps the focus when a closing menu hands it elsewhere),
// Save waits for a change, Enter and Save write only what changed, Escape and
// Cancel write nothing, Escape in the picker closes the picker alone, and a
// save on Enter goes on where the asker says.

import {
	DropdownMenu,
	DropdownMenuContent,
	DropdownMenuItem,
	DropdownMenuTrigger,
} from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
	closePlaneDialog,
	nameError,
	openPlaneDialog,
	type PlaneDialogRequest,
	renameTo,
} from "./dialog";
import { PlaneDialog } from "./PlaneDialog";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

// A small emoji set, so the picker's lazy load lands at once.
vi.mock("unicode-emoji-json/data-by-group.json", () => ({
	default: [
		{
			name: "Animals & Nature",
			slug: "animals_nature",
			emojis: [{ emoji: "🌱", name: "seedling", slug: "seedling", emoji_version: "0.6" }],
		},
	],
}));
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

let host: HTMLDivElement;
let root: Root;
const rename = vi.fn();
const setIcon = vi.fn();
const onDone = vi.fn();

beforeEach(() => {
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	rename.mockClear();
	setIcon.mockClear();
	onDone.mockClear();
	act(() => root.render(<PlaneDialog />));
});

afterEach(() => {
	act(() => closePlaneDialog());
	act(() => root.unmount());
	host.remove();
});

function open(more: Partial<PlaneDialogRequest> = {}) {
	act(() =>
		openPlaneDialog({
			planeId: "p1",
			name: "Notes",
			icon: "lucide:cpu",
			rename,
			setIcon,
			focus: "name",
			...more,
		}),
	);
}

const dialog = () => document.querySelector<HTMLElement>('[data-plane-dialog="p1"]');
/** The control the field's label names, by its `for`. */
const labelled = (text: string) => {
	const label = [...(dialog()?.querySelectorAll("label") ?? [])].find(
		(l) => l.textContent === text,
	);
	return label ? document.getElementById(label.htmlFor) : null;
};
const field = () => labelled("Name") as HTMLInputElement | null;
const error = () => dialog()?.querySelector('[data-slot="field-error"]')?.textContent ?? null;
const button = (name: string) =>
	[...(dialog()?.querySelectorAll<HTMLButtonElement>("button") ?? [])].find(
		(b) => b.textContent === name,
	);

const tile = () => dialog()?.querySelector<HTMLButtonElement>('button[aria-label="Change icon"]');
const picker = () => document.querySelector<HTMLElement>('[data-slot="icon-picker-content"]');
const search = () => picker()?.querySelector<HTMLInputElement>('input[type="search"]') ?? null;

/** Let every effect, timer and lazy load settle. */
async function settle() {
	await act(() => new Promise((r) => setTimeout(r, 20)));
}

function key(el: Element | null | undefined, k: string) {
	act(() => {
		el?.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }));
	});
}

/** Type `text` into an input (the name unless told), as React sees one. */
function type(text: string, el: HTMLInputElement | null = field()) {
	act(() => {
		const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
		set?.call(el, text);
		el?.dispatchEvent(new Event("input", { bubbles: true }));
	});
}

describe("renameTo", () => {
	it("is the typed name's slug, null for empty or unchanged", () => {
		expect(renameTo("  my notes ", "Notes")).toBe("my-notes");
		expect(renameTo("Notes", "Notes")).toBeNull();
		expect(renameTo(" ?! ", "Notes")).toBeNull();
		expect(renameTo("Fresh", "")).toBe("Fresh");
	});
});

describe("nameError", () => {
	it("refuses an emptied name, a name with nothing usable, and a sibling's name", () => {
		expect(nameError("My notes", "Notes")).toBeNull();
		expect(nameError("", "")).toBeNull();
		expect(nameError("  ", "Notes")).toBe("A plane needs a name");
		expect(nameError("?!", "Notes")).toBe("Use letters, digits, -, _ or .");
		expect(nameError("Work", "Notes", ["Work"])).toBe("Another plane here is named Work");
		// Its own name is no clash.
		expect(nameError("Notes", "Notes", ["Notes"])).toBeNull();
	});
});

describe("the plane dialog", () => {
	it("opens on the name, selected, under its title, close and the labelled icon tile", () => {
		open();
		expect(field()?.value).toBe("Notes");
		expect(document.activeElement).toBe(field());
		expect([field()?.selectionStart, field()?.selectionEnd]).toEqual([0, 5]);
		expect(labelled("Icon")).toBe(tile());
		expect(picker()).toBeNull();
		expect(dialog()?.querySelector('[data-slot="dialog-close-icon"]')).not.toBeNull();
		expect(dialog()?.textContent).toContain("Edit plane");
		expect(error()).toBeNull();
	});

	it("shows what is wrong with the name under it, and will not save it", () => {
		open({ taken: ["Work"] });
		type("Work");
		expect(error()).toBe("Another plane here is named Work");
		expect(field()?.getAttribute("aria-invalid")).toBe("true");
		expect(field()?.getAttribute("aria-describedby")).toContain("error");
		expect(button("Save")?.disabled).toBe(true);
		act(() => field()?.form?.requestSubmit());
		expect(dialog()).not.toBeNull();
		type("");
		expect(error()).toBe("A plane needs a name");
		type("?!");
		expect(error()).toBe("Use letters, digits, -, _ or .");
		type("Fresh");
		expect(error()).toBeNull();
		act(() => field()?.form?.requestSubmit());
		expect(rename).toHaveBeenCalledWith("Fresh");
	});

	it("keeps Save off until something changed", () => {
		open();
		expect(button("Save")?.disabled).toBe(true);
		type("My notes");
		expect(button("Save")?.disabled).toBe(false);
		// The same slug is no change.
		type(" Notes ");
		expect(button("Save")?.disabled).toBe(true);
	});

	it("saves a new name on Enter, and hands focus where the asker says", async () => {
		open({ onDone });
		type("My notes");
		act(() => field()?.form?.requestSubmit());
		expect(rename).toHaveBeenCalledWith("My-notes");
		expect(setIcon).not.toHaveBeenCalled();
		expect(dialog()).toBeNull();
		// Where focus goes once the dialog has let it go.
		await act(() => new Promise((r) => setTimeout(r, 0)));
		expect(onDone).toHaveBeenCalledOnce();
	});

	it("closes on Enter with nothing changed, writing nothing", () => {
		open();
		act(() => field()?.form?.requestSubmit());
		expect(rename).not.toHaveBeenCalled();
		expect(setIcon).not.toHaveBeenCalled();
		expect(dialog()).toBeNull();
	});

	it("cancels on Escape and on Cancel, writing nothing", () => {
		open();
		type("Other");
		key(field(), "Escape");
		expect(dialog()).toBeNull();
		open();
		expect(field()?.value).toBe("Notes");
		type("Other");
		act(() => button("Cancel")?.click());
		expect(dialog()).toBeNull();
		expect(rename).not.toHaveBeenCalled();
	});

	it("opens on the picker for Change icon, the caret in its search", async () => {
		open({ focus: "icon" });
		await settle();
		expect(picker()).not.toBeNull();
		expect(document.activeElement).toBe(search());
		expect(document.activeElement).not.toBe(field());
	});

	it("keeps the picker and its focus when the menu that opened it closes", async () => {
		// The real path: a kit menu's item opens the dialog, and the menu, closing
		// a beat later, hands focus back to its own trigger.
		const menuHost = document.createElement("div");
		document.body.append(menuHost);
		const menuRoot = createRoot(menuHost);
		act(() =>
			menuRoot.render(
				<DropdownMenu>
					<DropdownMenuTrigger>More</DropdownMenuTrigger>
					<DropdownMenuContent>
						<DropdownMenuItem
							onSelect={() =>
								openPlaneDialog({
									planeId: "p1",
									name: "Notes",
									icon: "",
									rename,
									setIcon,
									focus: "icon",
								})
							}
						>
							Change icon
						</DropdownMenuItem>
					</DropdownMenuContent>
				</DropdownMenu>,
			),
		);
		act(() => {
			menuHost
				.querySelector("button")
				?.dispatchEvent(
					new PointerEvent("pointerdown", { bubbles: true, button: 0, pointerType: "mouse" }),
				);
		});
		act(() => document.querySelector<HTMLElement>('[role="menuitem"]')?.click());
		await settle();
		expect(picker()).not.toBeNull();
		expect(picker()?.contains(document.activeElement)).toBe(true);
		expect(document.activeElement).not.toBe(field());
		act(() => menuRoot.unmount());
		menuHost.remove();
	});

	it("closes only the picker on Escape there, and hands focus to the tile", async () => {
		open({ focus: "icon" });
		await settle();
		key(search(), "Escape");
		await settle();
		expect(picker()).toBeNull();
		expect(dialog()).not.toBeNull();
		expect(document.activeElement).toBe(tile());
	});

	it("lands a pick on the tile, and saves the icon alone", async () => {
		// No icon yet: the picker opens on the emoji.
		open({ focus: "icon", icon: "" });
		await settle();
		type("seedling", search());
		key(search(), "Enter");
		await settle();
		expect(picker()).toBeNull();
		expect(document.activeElement).toBe(tile());
		expect(button("Save")?.disabled).toBe(false);
		act(() => button("Save")?.click());
		expect(setIcon).toHaveBeenCalledWith("emoji:🌱");
		expect(rename).not.toHaveBeenCalled();
	});

	it("removes an icon from the picker, on Save", async () => {
		open({ focus: "icon" });
		await settle();
		const remove = [...(picker()?.querySelectorAll("button") ?? [])].find(
			(b) => b.textContent === "Remove",
		);
		act(() => remove?.click());
		await settle();
		act(() => button("Save")?.click());
		expect(setIcon).toHaveBeenCalledWith("");
	});
});
