// Path urls on the wire (./paths.ts): a tab that lands on a path url asks the
// server which plane it names, but only once the server listens for
// `url.resolve`. An ask sent before would be dropped and never sent again,
// and the page would wait on it for good.

import type { TreeFrame } from "@nustackdev/ui-core";
import { History, tree as store } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import { slotPath } from "../slot/address";
import { slotIdOf } from "../slot/id";
import { mountSpace, spaceOp } from "../space/testing";
import { usePathUrls } from "./paths";
import { ensureLanding, resetRouter } from "./router";
import { heardWatches } from "./watched";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const SHELL = ["shell"];

let host: HTMLDivElement;
let root: Root;
let sent: TreeFrame[];

function Asker() {
	usePathUrls(SHELL);
	return null;
}

const asks = () =>
	sent
		.map((f) => f.payload as { event?: string; url?: string })
		.filter((p) => p?.event === "url.resolve")
		.map((p) => p.url);

beforeEach(() => {
	resetRouter();
	sent = [];
	store.setSender((f) => sent.push(f));
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	store.unwatchAll();
	store.setSender(null);
	window.history.replaceState(null, "", "/");
});

it("asks for the url landed on once the server listens, and once only", () => {
	window.history.replaceState(null, "", "/c/Notes");
	ensureLanding();
	act(() => root.render(<Asker />));
	// Not listened to yet: nothing sent into a session that would drop it.
	expect(asks()).toEqual([]);
	act(() => {
		store.watch(SHELL, "url.resolve");
		heardWatches();
	});
	expect(asks()).toEqual(["/c/Notes"]);
	act(() => heardWatches());
	expect(asks()).toEqual(["/c/Notes"]);
});

it("puts the bar on the shown plane's path, and again after a link to it by id", async () => {
	mountSpace();
	spaceOp("set_nodes", { nodes: [{ id: "p7", kind: "plane", name: "Notes", parent: "root" }] });
	const slot = slotPath(SHELL, slotIdOf("p7"));
	store.write(slot.map((seg) => [seg, null]));
	store.setProps(slot, { trail: [] });
	window.history.replaceState(null, "", "/c/@p7");
	ensureLanding();
	act(() => root.render(<Asker />));
	await act(async () => {});
	expect(window.location.pathname).toBe("/c/Notes");
	// A sidebar row links the plane already shown by its id.
	await act(async () => History.push("/c/@p7?k=1"));
	await act(async () => {});
	expect(window.location.pathname + window.location.search).toBe("/c/Notes?k=1");
});
