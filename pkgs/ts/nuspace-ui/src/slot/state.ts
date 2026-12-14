// The Slot node: one open slot, at `<shell>/slots/<slot>` (./address.ts).
// Mirrors `nuspace/web/refs/slot.py`; the device writes it, nothing else.
//
// It holds what the device knows about the slot and the plane never says:
//
//   set_slot      the plane it shows and its trail, the planes above it by
//                 id, top first. Names, titles and icons are the space
//                 store's (../space/store.ts), fed beside it
//   set_fallback  why the slot shows no plane body, or null once it does:
//                 `absent` (no such plane), `failed` (its run ended failed,
//                 with the error), `silent` (it draws nothing), `protocol`
//                 (a PlaneRef this browser cannot read)
//   set_run       the run whose drawing the slot shows, "" for none: kept as
//                 `run`. The slot draws `drawn`, the run it shows now: the
//                 first run named at once, a later one once it painted
//                 (./stage.ts `swapRun`), so a restart keeps showing until
//                 the new run paints. `named` keeps the runs named since
//                 the one drawn, the ones a swap takes down
//   explorer.*    the explorer's facts (`explorer.info`), the ids of its
//                 cards by change (`explorer.insert`, `.remove`, `.clear` on
//                 the `explorer` node under this one, ../core/lists.ts) and
//                 whether the plane holds more (`explorer.more`), while the
//                 slot's viewer is the explorer
//
// Each lands as its own op or as a `write` whose payload names it.
//
// The editor's browser state (caret, selection, ghosts) is this node's
// LOCAL slot too, so a run restart, which redraws the PlaneRef, keeps it.
//
// The node comes with the first write and goes with the server's erase when
// the slot closes; the browser drops it itself first (./stage.ts).

import type { NodeHandler, Path, Props } from "@nustackdev/ui-core";
import { type NodeEntry, tree, useNodeSelect } from "@nustackdev/ui-kit";
import { applyListAt, ensureNode, useListIds } from "../core/lists";

/** Why a slot shows no plane body. */
export type FallbackReason = "absent" | "failed" | "silent" | "protocol";

const REASONS: readonly string[] = ["absent", "failed", "silent", "protocol"];

export type Fallback = { reason: FallbackReason; error: string };

function record(raw: unknown): Record<string, unknown> {
	return raw && typeof raw === "object" && !Array.isArray(raw)
		? (raw as Record<string, unknown>)
		: {};
}

/** A wire fallback, or null for none (or one this browser does not know). */
export function coerceFallback(raw: unknown): Fallback | null {
	const r = record(raw);
	const reason = typeof r.reason === "string" ? r.reason : "";
	if (!REASONS.includes(reason)) return null;
	return { reason: reason as FallbackReason, error: typeof r.error === "string" ? r.error : "" };
}

/** A wire trail: ids top first, given bare or as `{id}`. */
export function coerceTrail(raw: unknown): string[] {
	if (!Array.isArray(raw)) return [];
	const out: string[] = [];
	for (const e of raw) {
		const id = typeof e === "string" ? e : String(record(e).id ?? "");
		if (id) out.push(id);
	}
	return out;
}

/** Apply one op to a Slot node's props. Pure, so it is testable. */
export function applySlotOp(props: Props, op: string, payload: unknown): void {
	const p = record(payload);
	if (op === "set_slot") {
		if (typeof p.plane === "string") props.plane = p.plane;
		const trail = coerceTrail(p.trail);
		const was = props.trail as string[] | undefined;
		if (!was || was.length !== trail.length || was.some((id, i) => id !== trail[i]))
			props.trail = trail;
		return;
	}
	if (op === "set_fallback") {
		// A null payload, or `{fallback: null}`, clears it.
		const raw = payload && "reason" in p ? p : p.fallback;
		props.fallback = coerceFallback(raw);
		return;
	}
	if (op === "set_run") {
		const run = typeof p.run === "string" ? p.run : "";
		props.run = run;
		// Every run named since the one drawn, oldest first: the only runs a
		// swap may take down. A run not named yet keeps its early frames.
		const named = Array.isArray(props.named) ? (props.named as string[]) : [];
		if (run && !named.includes(run)) props.named = [...named, run];
		// The first run named draws at once; a later one once it painted.
		if (!props.drawn) props.drawn = run;
		return;
	}
	if (op === "explorer.info") {
		props.explorer = p.info ?? null;
	}
}

const OPS = [
	"set_slot",
	"set_fallback",
	"set_run",
	"explorer.info",
	"explorer.insert",
	"explorer.remove",
	"explorer.clear",
	"explorer.more",
] as const;

/** The node under a Slot node that keeps the explorer's cards. */
const EXPLORER = "explorer";

/** Where the explorer's cards of the slot at `path` are kept. */
export function explorerPath(path: Path): Path {
	return [...path, EXPLORER];
}

function apply(
	path: Path,
	op: string,
	payload: unknown,
	update: Parameters<NodeHandler>[0]["update"],
): void {
	if (op === "explorer.more") {
		ensureNode(explorerPath(path));
		tree.setProps(explorerPath(path), { more: record(payload).more === true });
		return;
	}
	if (op.startsWith("explorer.") && op !== "explorer.info") {
		applyListAt(explorerPath(path), op.slice("explorer.".length), payload);
		return;
	}
	update((props) => applySlotOp(props, op, payload));
}

function handler(op: string): NodeHandler {
	return (ctx, payload) => apply(ctx.path, op, payload, ctx.update);
}

/** The Slot node type: draws nothing, the slot component reads it by path. */
export const SlotRef: NodeEntry = {
	component: () => null,
	handlers: {
		...Object.fromEntries(OPS.map((op) => [op, handler(op)])),
		write: (ctx, payload) => apply(ctx.path, String(record(payload).op ?? ""), payload, ctx.update),
	},
};

// -- Reads -------------------------------------------------------------------
//
// One prop each, so a keystroke in the editor's LOCAL re-renders none of them.

function useSlotProp<T>(path: Path, key: string): T | undefined {
	return useNodeSelect(path, (n) => n?.props[key] as T | undefined);
}

const NO_TRAIL: string[] = [];

/** The planes above the slot's, top first, by id. Empty until it lands. */
export function useSlotTrail(path: Path): string[] {
	return useSlotProp<string[]>(path, "trail") ?? NO_TRAIL;
}

/** Whether the device has written the slot yet. */
export function useSlotLanded(path: Path): boolean {
	return useSlotProp<string>(path, "plane") !== undefined;
}

/** Why the slot shows no plane body, null when it does (or has not heard yet). */
export function useSlotFallback(path: Path): Fallback | null {
	return useSlotProp<Fallback>(path, "fallback") ?? null;
}

/** The explorer's raw facts, null until they land. */
export function useSlotExplorer(path: Path): unknown {
	return useSlotProp<unknown>(path, "explorer") ?? null;
}

/** The ids of the explorer's cards, in order. Re-renders when that list moves. */
export function useExplorerCards(path: Path): string[] {
	return useListIds(explorerPath(path));
}

/** Whether the plane holds cells past the explorer's cards. */
export function useExplorerMore(path: Path): boolean {
	return useNodeSelect(explorerPath(path), (n) => n?.props.more === true);
}

/** The run the device names for the slot, "" for none (yet). */
export function useSlotRun(path: Path): string {
	return useSlotProp<string>(path, "run") ?? "";
}
