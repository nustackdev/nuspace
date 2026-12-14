// Test helpers: the space store fed as the server would feed it.

import type { Path } from "@nustackdev/ui-core";
import { tree } from "@nustackdev/ui-kit";
import { type PlaneTree, ROOT_ID } from "../sidebar/types";
import { applySpaceOp, SPACE } from "./store";

/** Bring the SpaceRef node into being at `at`, empty. */
export function mountSpace(at: Path = SPACE): void {
	tree.write(at.map((seg, i) => [seg, i === at.length - 1 ? "SpaceRef" : null, {}]));
}

/** Apply `op` to the space node, as a frame of that op would. */
export function spaceOp(op: string, payload: unknown, at: Path = SPACE): void {
	if (!tree.getIn(at)) mountSpace(at);
	tree.batch(() => applySpaceOp(at, op, payload));
}

/** Feed `planes` as the sidebar driver would: every row a node, every branch its ids. */
export function feedTree(planes: PlaneTree, at: Path = SPACE): void {
	const nodes = Object.values(planes)
		.filter((r) => r.id !== ROOT_ID)
		.map((r) => ({
			id: r.id,
			kind: "plane",
			name: r.name,
			title: r.title,
			icon: r.icon,
			classes: ["web"],
			system: r.system,
			parent: r.parent,
			spec: r.spec,
		}));
	spaceOp("set_nodes", { nodes }, at);
	for (const r of Object.values(planes)) {
		if (r.id !== ROOT_ID && !r.children.length) continue;
		spaceOp("tree.clear", { parent: r.id }, at);
		spaceOp("tree.insert", { parent: r.id, ids: r.children, after: "" }, at);
	}
}
