// The phone's planes tree pages like desktop's: a branch holding more than
// its window shows a "Show more" line, and a tap on it asks the next page.

import type { TreeFrame } from "@nustackdev/ui-core";
import { TooltipProvider, TouchProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { resetRouter } from "../../core/router";
import { resetFolds } from "../../sidebar/state";
import { coerceTree, ROOT_ID } from "../../sidebar/types";
import { SPACE } from "../../space/store";
import { feedTree, spaceOp } from "../../space/testing";
import { MobileSidebar } from "./MobileSidebar";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;
let sent: TreeFrame[] = [];

beforeEach(() => {
	resetRouter();
	sent = [];
	tree.setSender((f) => sent.push(f));
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	resetFolds();
	tree.setSender(null);
	tree.remove(SPACE);
	tree.remove(["sidebar"]);
});

describe("the phone's planes tree", () => {
	it("shows a branch's Show more while it holds more, and asks a page more", () => {
		act(() => {
			tree.write([["sidebar", "SidebarRef"]]);
			feedTree(
				coerceTree([
					{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children: ["a", "b"] },
					{ id: "a", kind: "plane", title: "A", parent: ROOT_ID, children: [] },
					{ id: "b", kind: "plane", title: "B", parent: ROOT_ID, children: [] },
				]),
			);
		});
		act(() => {
			root.render(
				<TouchProvider value>
					<TooltipProvider>
						<MobileSidebar />
					</TooltipProvider>
				</TouchProvider>,
			);
		});
		const more = () => host.querySelector<HTMLElement>(`[data-branch-more="${ROOT_ID}"]`);
		expect(host.querySelector('[data-plane-row="b"]')).not.toBeNull();
		expect(more()).toBeNull();
		act(() => spaceOp("tree.more", { parent: ROOT_ID, more: true }));
		expect(more()?.textContent).toContain("Show more");
		act(() => more()?.click());
		expect(sent.at(-1)).toMatchObject({
			ref: ["sidebar", "ops", "plane.page"],
			payload: { plane_id: ROOT_ID },
		});
	});
});
