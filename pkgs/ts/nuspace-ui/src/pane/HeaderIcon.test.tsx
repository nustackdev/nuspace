// The plane's icon on its crumb in the pane header, rendered in jsdom: always
// there (its own, else its gricon), and a click opens the picker.

import { TooltipProvider } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HeaderIcon } from "./HeaderIcon";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;
const onChange = vi.fn();

function render(value: unknown) {
	act(() => {
		root.render(
			<TooltipProvider>
				<HeaderIcon value={value} id="p_7f2a" onChange={onChange} />
			</TooltipProvider>,
		);
	});
}

const button = () => {
	const el = host.querySelector<HTMLButtonElement>('button[aria-label="Change icon"]');
	if (!el) throw new Error("no icon button");
	return el;
};

/** The glyph drawn: a lucide svg's class names it, an emoji is its text, a gricon its slot. */
const drawn = () => {
	const mark = button().querySelector('[data-kind="gricon"]');
	if (mark) return "gricon";
	const svg = button().querySelector("svg");
	return svg ? (svg.getAttribute("class") ?? "") : (button().textContent ?? "");
};

/** Radix opens a popover on a click. Let the picker settle inside the act. */
async function open() {
	await act(async () => {
		button().click();
		await new Promise((r) => setTimeout(r, 0));
	});
}

/** A button in the open picker, by its label or its text. */
const inPicker = (name: string) =>
	[...document.body.querySelectorAll<HTMLButtonElement>("button")].find(
		(b) => b.getAttribute("aria-label") === name || b.textContent === name,
	);

beforeEach(() => {
	window.localStorage.clear();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	onChange.mockClear();
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
});

describe("header icon", () => {
	it("always shows a button, falling back to the gricon of the plane's id", () => {
		render(undefined);
		expect(button().type).toBe("button");
		expect(drawn()).toBe("gricon");
	});

	it("draws the plane's own icon, an emoji as text", () => {
		render("emoji:🐱");
		expect(drawn()).toBe("🐱");
	});

	it("opens the picker on a click, and a pick sends the icon", async () => {
		// An icon from the pack opens on the Icons tab, which needs no emoji data.
		render("lucide:cpu");
		await open();
		expect(button().getAttribute("aria-expanded")).toBe("true");
		act(() => inPicker("folder")?.click());
		expect(onChange).toHaveBeenCalledWith("lucide:folder");
		// Kept under nuspace's own key, so picks made before the kit picker stay.
		expect(window.localStorage.getItem("nuspace.icons.recent")).toBe('["lucide:folder"]');
		expect(button().getAttribute("aria-expanded")).toBe("false");
	});

	it("clears the icon on remove, so the gricon shows again", async () => {
		render("lucide:cpu");
		await open();
		act(() => inPicker("Remove")?.click());
		expect(onChange).toHaveBeenCalledWith("");
	});
});
