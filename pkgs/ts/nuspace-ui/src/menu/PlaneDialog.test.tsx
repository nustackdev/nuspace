// The plane dialog, rendered in jsdom: it opens on the name or on the picker,
// Enter and Save write only what changed, Escape and Cancel write nothing,
// and a save on Enter goes on where the asker says.

import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { closePlaneDialog, openPlaneDialog, type PlaneDialogRequest, renameTo } from "./dialog";
import { PlaneDialog } from "./PlaneDialog";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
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
const field = () => dialog()?.querySelector<HTMLInputElement>('input[aria-label="Name"]') ?? null;
const button = (name: string) =>
	[...(dialog()?.querySelectorAll<HTMLButtonElement>("button") ?? [])].find(
		(b) => b.textContent === name,
	);

/** Type `text` into the name, as React sees an input. */
function type(text: string) {
	const el = field();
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

describe("the plane dialog", () => {
	it("opens on the name, the icon button beside it", () => {
		open();
		expect(field()?.value).toBe("Notes");
		expect(document.activeElement).toBe(field());
		expect(dialog()?.querySelector('button[aria-label="Change icon"]')).not.toBeNull();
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

	it("saves from the Save button, and writes nothing that did not change", () => {
		open();
		act(() => button("Save")?.click());
		expect(rename).not.toHaveBeenCalled();
		expect(setIcon).not.toHaveBeenCalled();
		expect(dialog()).toBeNull();
	});

	it("cancels on Escape and on Cancel, writing nothing", () => {
		open();
		type("Other");
		act(() => {
			field()?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
		});
		expect(dialog()).toBeNull();
		open();
		expect(field()?.value).toBe("Notes");
		type("Other");
		act(() => button("Cancel")?.click());
		expect(dialog()).toBeNull();
		expect(rename).not.toHaveBeenCalled();
	});

	it("opens on the picker for Change icon", () => {
		open({ focus: "icon" });
		expect(document.querySelector('[data-slot="icon-picker-content"]')).not.toBeNull();
	});
});
