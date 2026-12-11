// The shell's link drag (./linkDrag.ts): a plane link drags as its plane,
// from a markdown cell, a PageLinkRef and raw html alike, the browser's own
// types kept; another site's link, a link being edited, a link that says no
// and a selection's drag stay as they are. A path url not resolved yet
// travels as its href and lands once the router knows it.

import { NodeView, TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { onResolveAsk, resetRouter, setResolved, setRoles } from "../core/router";
import { dragging, endDrag, PLANE_MIME, readDrag } from "./dnd";
import { catchLinkDrags } from "./linkDrag";
import { fireDragStart } from "./linkDrag.testing";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;
let off: () => void;

beforeEach(() => {
	resetRouter();
	setRoles({ home: "p_home" });
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	off = catchLinkDrags(host);
});

afterEach(() => {
	off();
	act(() => root.unmount());
	host.remove();
	tree.getState().remove([]);
	endDrag();
});

/** Draw the node `type` with `props` in the host, as a cell draws it. */
function drawNode(type: string, props: Record<string, unknown>) {
	act(() => {
		tree.getState().write([["n", type, props]]);
		root.render(
			<TooltipProvider>
				<div data-pane="host_plane">
					<NodeView path={["n"]} />
				</div>
			</TooltipProvider>,
		);
	});
}

/** Raw html in the host, as a cell's html. */
function drawHtml(html: string) {
	act(() => root.render(null));
	const pane = document.createElement("div");
	pane.dataset.pane = "host_plane";
	pane.innerHTML = html;
	host.replaceChildren(pane);
}

const anchor = () => host.querySelector("a") as HTMLAnchorElement;
const payload = (raw: string | undefined) => (raw ? JSON.parse(raw) : null);

describe("a plane link drags as its plane", () => {
	it("from a markdown cell, with the link's params, still a link to the browser", () => {
		drawNode("MarkdownRef", { value: "See [notes](/c/@notes?run=4).", readonly: true });
		const a = anchor();
		expect(a.getAttribute("href")).toBe("/c/@notes?run=4");
		const started = fireDragStart(a, a.href);
		expect(payload(started.data[PLANE_MIME])).toEqual({ plane: "notes", params: { run: "4" } });
		expect(started.data["text/uri-list"]).toBe(a.href);
		expect(started.data["text/plain"]).toBe(a.href);
		expect(started.effectAllowed).toBe("all");
		expect(dragging()).toEqual({ kind: "plane", link: { plane: "notes", params: { run: "4" } } });
	});

	it("from a PageLinkRef, its chip of the link's text", () => {
		drawNode("PageLinkRef", { href: "/c/@road", title: "Roadmap" });
		const started = fireDragStart(anchor(), anchor().href);
		expect(payload(started.data[PLANE_MIME])).toEqual({ plane: "road", params: {} });
		expect(started.image?.textContent).toContain("Roadmap");
	});

	it("from a raw <a> in cell html, grabbed by its inner text", () => {
		drawHtml('<p>A <a href="/c/@raw_1?k=v"><b>raw</b> link</a></p>');
		const inner = host.querySelector("b") as Element;
		const started = fireDragStart(inner, anchor().href);
		expect(payload(started.data[PLANE_MIME])).toEqual({ plane: "raw_1", params: { k: "v" } });
	});

	it("ends with the drag: nothing is being dragged after", () => {
		drawHtml('<a href="/c/@raw_1">raw</a>');
		fireDragStart(anchor(), anchor().href);
		expect(dragging()).not.toBeNull();
		anchor().dispatchEvent(new Event("dragend", { bubbles: true }));
		expect(dragging()).toBeNull();
	});
});

describe("a path url", () => {
	it("resolved already: its plane, the link's params", () => {
		setResolved("/c/Work/notes", "n1");
		drawHtml('<a href="/c/Work/notes?x=1">notes</a>');
		const started = fireDragStart(anchor(), anchor().href);
		expect(payload(started.data[PLANE_MIME])).toEqual({ plane: "n1", params: { x: "1" } });
	});

	it("not resolved yet: its href, the server asked, read as its plane once answered", () => {
		const asks: string[] = [];
		const stop = onResolveAsk((u) => asks.push(u));
		drawHtml('<a href="/c/Work/plan?x=1">plan</a>');
		const started = fireDragStart(anchor(), anchor().href);
		expect(payload(started.data[PLANE_MIME])).toEqual({ href: "/c/Work/plan?x=1" });
		expect(asks).toContain("/c/Work/plan");
		const data = { getData: (t: string) => started.data[t] ?? "" } as unknown as DataTransfer;
		expect(dragging()).toBeNull();
		expect(readDrag(data)).toBeNull();
		setResolved("/c/Work/plan", "p9");
		const link = { plane: "p9", params: { x: "1" } };
		expect(dragging()).toEqual({ kind: "plane", link });
		expect(readDrag(data)).toEqual({ kind: "plane", link });
		stop();
	});
});

describe("left alone", () => {
	const none = (target: Node) => {
		const started = fireDragStart(target, "u");
		expect(started.data[PLANE_MIME]).toBeUndefined();
		expect(dragging()).toBeNull();
	};

	it("another site's link, even a plane-shaped one", () => {
		drawNode("LinkRef", { href: "https://example.com/c/@notes", label: "elsewhere" });
		none(anchor());
	});

	it("a desk url and a hash", () => {
		drawHtml('<a href="/d/abcd1234">desk</a><a href="/c/@x#top">hash</a>');
		for (const a of host.querySelectorAll("a")) none(a);
	});

	it("a link in an editable cell", () => {
		drawHtml('<div contenteditable="true"><a href="/c/@notes">notes</a></div>');
		none(anchor());
	});

	it("a link in a markdown cell being edited", () => {
		drawNode("MarkdownRef", { value: "[notes](/c/@notes)", readonly: false });
		const a = anchor();
		expect(a).not.toBeNull();
		none(a);
	});

	it("a link that says draggable=false, and one inside a drag source of its own", () => {
		drawHtml(
			'<a draggable="false" href="/c/@notes">no</a><div draggable="true"><a href="/c/@own">own</a></div>',
		);
		for (const a of host.querySelectorAll("a")) none(a);
	});

	it("a drag of a selection: it starts on a text node", () => {
		drawHtml('<a href="/c/@notes">notes</a>');
		none(anchor().firstChild as Text);
	});
});
