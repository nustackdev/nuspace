// A List's item: marked with its key (the kit's item marker) only when the
// List draws plainly, the air above it inside its box only when spaced, and
// the cell with the input line under it drawn inside.

import { ITEM_KEY_ATTR } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it } from "vitest";
import { ListItem } from "./item";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

function drawn(props: { marked: boolean; spaced: boolean }): HTMLElement {
	const host = document.createElement("div");
	act(() =>
		createRoot(host).render(
			<ListItem id="c1" {...props}>
				<span data-cell="c1" />
				<span data-line="" />
			</ListItem>,
		),
	);
	return host.firstElementChild as HTMLElement;
}

describe("ListItem", () => {
	it("carries its key as the item marker when marked", () => {
		expect(drawn({ marked: true, spaced: false }).getAttribute(ITEM_KEY_ATTR)).toBe("c1");
	});

	it("carries no marker when the list's own box does", () => {
		expect(drawn({ marked: false, spaced: false }).hasAttribute(ITEM_KEY_ATTR)).toBe(false);
	});

	it("holds the air above it inside its box only when spaced", () => {
		expect(drawn({ marked: true, spaced: true }).className).toContain("pt-doc-cell-gap");
		expect(drawn({ marked: true, spaced: false }).className).not.toContain("pt-doc-cell-gap");
	});

	it("draws what it is handed inside, in order", () => {
		const el = drawn({ marked: true, spaced: false });
		expect(el.dataset.listItem).toBe("");
		expect([...el.children].map((c) => c.outerHTML)).toEqual([
			'<span data-cell="c1"></span>',
			'<span data-line=""></span>',
		]);
	});
});
