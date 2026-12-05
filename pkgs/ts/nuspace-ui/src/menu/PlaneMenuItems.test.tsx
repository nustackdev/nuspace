// The plane menu's id row, rendered in jsdom: it copies the plane's id, and
// is left out where the menu shows the id itself.

import type * as React from "react";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PlaneMenuItems } from "./PlaneMenuItems";
import type { MenuParts } from "./parts";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;
const writeText = vi.fn(() => Promise.resolve());

beforeEach(() => {
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	writeText.mockClear();
	Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
	// The writeText spy is the secure-page path: jsdom is not one.
	Object.defineProperty(window, "isSecureContext", { value: true, configurable: true });
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
});

/** Plain buttons for the menu's parts, so the rows render without a menu open. */
const parts: MenuParts = {
	Item: ({ children, onSelect, disabled }) => (
		<button
			type="button"
			disabled={disabled}
			onClick={(e: React.MouseEvent) => onSelect?.(e.nativeEvent)}
		>
			{children}
		</button>
	),
	Separator: () => <hr />,
	Shortcut: () => null,
};

function renderMenu(copyId?: boolean) {
	act(() => {
		root.render(<PlaneMenuItems parts={parts} planeId="p1" copyId={copyId} />);
	});
}

const row = (text: string) =>
	[...host.querySelectorAll("button")].find((b) => b.textContent === text);

describe("the plane menu", () => {
	it("copies the plane ID", async () => {
		renderMenu();
		await act(async () => {
			row("Copy plane ID")?.click();
		});
		expect(writeText).toHaveBeenLastCalledWith("p1");
	});

	it("leaves Copy plane ID out where the menu shows the id itself", () => {
		renderMenu(false);
		expect(row("Copy plane ID")).toBeUndefined();
	});
});
