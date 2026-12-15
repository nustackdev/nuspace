// Test helpers: the space store fed as the server would feed it.

import type { Path } from "@nustackdev/ui-core";
import { tree } from "@nustackdev/ui-kit";
import { type PlaneTree, ROOT_ID } from "../sidebar/types";
import { applySpaceOp, entryKey, runKey, SPACE } from "./store";
import type { NodeKind } from "./types";

/** Bring the SpaceRef node into being at `at`, empty. */
export function mountSpace(at: Path = SPACE): void {
	tree.write(at.map((seg, i) => [seg, i === at.length - 1 ? "SpaceRef" : null, {}]));
}

/** Apply `op` to the space node, as a frame of that op would. */
export function spaceOp(op: string, payload: unknown, at: Path = SPACE): void {
	if (!tree.getIn(at)) mountSpace(at);
	tree.batch(() => applySpaceOp(at, op, payload));
}

/** A node in its place, as a test writes it: split into its rows by `seedNodes`. */
export type Seed = {
	id: string;
	kind?: string;
	name?: string;
	title?: string;
	icon?: string;
	classes?: string[];
	system?: boolean;
	parent?: string;
	spec?: string;
	source?: string;
	draws?: boolean | null;
	removed?: boolean;
};

/**
 * Feed `seeds` as the server would once something watched them: a node row
 * each, an entry row each under its permalink, and a source row for each
 * that carries one.
 */
export function seedNodes(seeds: readonly Seed[], at: Path = SPACE): void {
	const nodes: Record<string, unknown> = {};
	const entries: Record<string, unknown> = {};
	const sources: Record<string, unknown> = {};
	for (const s of seeds) {
		const kind = (s.kind ?? "plane") as NodeKind;
		const parent = s.parent ?? "";
		nodes[s.id] = {
			id: s.id,
			kind,
			classes: s.classes ?? [],
			icon: s.icon ?? "",
			spec: s.spec ?? "",
			system: s.system ?? false,
			draws: s.draws ?? null,
		};
		const key = entryKey(parent, s.id, kind);
		entries[key] = {
			key,
			node: s.id,
			parent,
			name: s.name || s.title || "",
			path: "",
			removed: s.removed ?? false,
		};
		if (s.source !== undefined) sources[s.id] = { id: s.id, source: s.source };
	}
	spaceOp("set_rows", { table: "nodes", rows: nodes }, at);
	spaceOp("set_rows", { table: "entries", rows: entries }, at);
	if (Object.keys(sources).length) spaceOp("set_rows", { table: "sources", rows: sources }, at);
}

/** Feed run `run`'s row for `cell` (its exec in it), or for the run itself. */
export function seedRun(
	run: string,
	cell: string | undefined,
	state: string,
	error = "",
	at: Path = SPACE,
): void {
	const key = runKey(run, cell);
	spaceOp(
		"set_rows",
		{
			table: "runs",
			rows: {
				[key]: { id: key, node: cell ?? "", entry: "", state, error, started: null, ended: null },
			},
		},
		at,
	);
}

/** Feed `planes` as the server would: every row an entry and a node, every branch its ids. */
export function feedTree(planes: PlaneTree, at: Path = SPACE): void {
	seedNodes(
		Object.values(planes)
			.filter((r) => r.id !== ROOT_ID)
			.map((r) => ({
				id: r.id,
				kind: "plane",
				name: r.name || r.title,
				icon: r.icon,
				classes: ["web"],
				system: r.system,
				parent: r.parent,
				spec: r.spec,
			})),
		at,
	);
	for (const r of Object.values(planes)) {
		if (r.id !== ROOT_ID && !r.children.length) continue;
		spaceOp("tree.clear", { parent: r.id }, at);
		spaceOp("tree.insert", { parent: r.id, ids: r.children, after: "" }, at);
	}
}
