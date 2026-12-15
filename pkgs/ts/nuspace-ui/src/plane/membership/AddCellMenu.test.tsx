// The + menu, alone: closed until asked for, the cell types grouped as the
// `/` menu groups them, and a pick hands its spec up once and closes it.

import { TooltipProvider } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { closeAddCell, openAddCell } from "../../mobile/addCell";
import type { CellSpec } from "../base/types";
import { AddCellMenu } from "./AddCellMenu";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

const SPECS: CellSpec[] = [
	{ name: "nuverse.prose", label: "Prose", group: "nuverse" },
	{ name: "acme.chart", label: "Chart", group: "acme" },
];

let host: HTMLDivElement;
let root: Root;
let onPick: ReturnType<typeof vi.fn<(spec: CellSpec) => void>>;

const menu = () => document.querySelector<HTMLElement>("[data-add-cell-menu]");
const item = (name: string) =>
	document.querySelector<HTMLElement>(`[data-add-cell-menu] [data-spec='${name}']`);

beforeEach(() => {
	onPick = vi.fn<(spec: CellSpec) => void>();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	act(() =>
		root.render(
			<TooltipProvider>
				<AddCellMenu cellSpecs={SPECS} onPick={onPick} />
			</TooltipProvider>,
		),
	);
});

afterEach(() => {
	act(() => closeAddCell());
	act(() => root.unmount());
	host.remove();
	document.body.replaceChildren();
});

it("draws nothing until the + asks for it", () => {
	expect(menu()).toBeNull();
	act(() => openAddCell());
	expect(menu()).not.toBeNull();
});

it("lists every spec, the empty program too", () => {
	act(() => openAddCell());
	expect(menu()?.textContent).toContain("Prose");
	expect(menu()?.textContent).toContain("Chart");
	expect(item("")).not.toBeNull();
	expect(item("nuverse.prose")).not.toBeNull();
	expect(item("acme.chart")).not.toBeNull();
});

it("hands the picked spec up once, and closes", () => {
	act(() => openAddCell());
	act(() => item("acme.chart")?.click());
	expect(onPick).toHaveBeenCalledExactlyOnceWith(SPECS[1]);
	expect(menu()).toBeNull();
});

it("closes on a close from outside, handing nothing up", () => {
	act(() => openAddCell());
	act(() => closeAddCell());
	expect(menu()).toBeNull();
	expect(onPick).not.toHaveBeenCalled();
});
