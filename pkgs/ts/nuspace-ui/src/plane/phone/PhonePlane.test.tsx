// The PlaneRef's phone face: the same node desktop draws, flattened. Its
// cells one under another in reading order (a strip column by column), each
// a bare frame with no gutter; the add menu adds at the end through the
// arrangement, even with the arrangement off (an append); a plane with add
// off says it has nothing to add, and one with remove off offers no delete.

import { OPS, type TreeFrame } from "@nustackdev/ui-core";
import { NodeView, register, TooltipProvider, tree, unbatch } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { openAddCell } from "../../mobile/addCell";
import { uiPath } from "../../slot/address";
import { mountSpace, spaceOp } from "../../space/testing";
import { PLANE_REF, planeEntry } from "../base/ref";
import { ARRANGEMENT, MEMBERSHIP } from "../base/wire";
import { PhonePlane } from "./PhonePlane";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView = () => {};

register(PLANE_REF, planeEntry(PhonePlane));

const SHELL = ["shell"];
const PATH = uiPath(SHELL, "p1", "", "p1");
const STRIP = [
	{ kind: "cell", cell: "a" },
	{
		kind: "strip",
		columns: [
			{ cells: ["b", "c"], share: 0.5 },
			{ cells: ["d"], share: 0.5 },
		],
	},
];

/** A List's ids, sent by change rather than as a prop. */
const LISTED = "~listed";

let host: HTMLDivElement;
let root: Root;
let sent: TreeFrame[] = [];

const events = () =>
	unbatch(sent)
		.filter((f) => f.op === OPS.notify)
		.map((f) => {
			const { event, ...fields } = f.payload as Record<string, unknown>;
			return [event, fields];
		})
		.filter(([event]) => event !== "slot.shown");

function paint(props: Record<string, unknown>, ...ids: string[]) {
	act(() => {
		spaceOp("set_nodes", {
			nodes: ids.map((id) => ({
				id,
				kind: "cell",
				name: id,
				parent: "p1",
				source: "",
				draws: false,
			})),
		});
		const { [LISTED]: listed, ...rest } = props;
		tree.write(
			PATH.map((s, i) => [s, i === PATH.length - 1 ? PLANE_REF : null]),
			{ protocol: 3, ...rest },
		);
		if (Array.isArray(listed)) {
			tree.dispatch({ op: ARRANGEMENT.clear, ref: PATH, payload: {} });
			tree.dispatch({ op: ARRANGEMENT.insert, ref: PATH, payload: { ids: listed, after: "" } });
		}
		root.render(
			<TooltipProvider>
				<NodeView path={PATH} />
			</TooltipProvider>,
		);
	});
}

/** A plane's props: `kind` with `ids` (a List) or `rows` (a Layout), add and remove on, then `more`. */
function plane(kind: "list" | "layout", shown: unknown[], more: Record<string, unknown> = {}) {
	return {
		[ARRANGEMENT.kind]: kind,
		[ARRANGEMENT.enabled]: true,
		[kind === "list" ? LISTED : ARRANGEMENT.rows]: shown,
		[MEMBERSHIP.addEnabled]: true,
		[MEMBERSHIP.removeEnabled]: true,
		...more,
	};
}

beforeEach(() => {
	sent = [];
	mountSpace();
	tree.setSender((f) => sent.push(f));
	tree.setWatchAll(true);
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	document.body.replaceChildren();
	tree.remove(SHELL);
	tree.remove(["space"]);
	tree.setSender(null);
	tree.setWatchAll(false);
});

describe("the phone face", () => {
	it("stacks the cells in reading order, each a bare frame", () => {
		paint(plane("layout", STRIP), "a", "b", "c", "d");
		const shown = [...host.querySelectorAll("[data-cell-options]")];
		expect(shown.map((c) => c.getAttribute("data-cell-options"))).toEqual(["a", "b", "c", "d"]);
		expect(host.querySelector("[data-frame='full']")).toBeNull();
		expect(host.querySelectorAll("[data-frame='bare']")).toHaveLength(4);
		expect(host.querySelector("[data-cell-grip]")).toBeNull();
	});

	it("adds at the end through the arrangement, its own last row, the arrangement off too", () => {
		paint(plane("layout", STRIP, { [ARRANGEMENT.enabled]: false }), "a", "b", "c", "d");
		act(() => openAddCell());
		const empty = document.querySelector<HTMLElement>("[data-add-cell-menu] [data-spec='']");
		act(() => empty?.click());
		const [event, fields] = events()[0] as [string, Record<string, unknown>];
		expect(event).toBe(MEMBERSHIP.add);
		expect(fields.at).toEqual([...STRIP, { kind: "cell", cell: fields.token }]);
	});

	it("says what an empty plane holds, with add on and off", () => {
		paint(plane("list", []));
		expect(host.textContent).toContain("No cells yet. Tap + to add one.");
		paint(plane("list", [], { [MEMBERSHIP.addEnabled]: false }));
		expect(host.textContent).toContain("No cells on this plane.");
	});
});
