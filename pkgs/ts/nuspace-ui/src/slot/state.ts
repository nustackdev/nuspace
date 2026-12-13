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
//   set_explorer  the explorer's facts, while the slot's viewer is explorer
//
// Each lands as its own op or as a `write` whose payload names it.
//
// The editor's browser state (caret, selection, ghosts) is this node's
// LOCAL slot too, so a run restart, which redraws the PlaneRef, keeps it.
//
// The node comes with the first write and goes with the server's erase when
// the slot closes; the browser drops it itself first (./stage.ts).

import type { NodeHandler, Path, Props } from "@nustackdev/ui-core";
import { getNode } from "@nustackdev/ui-core";
import { type NodeEntry, useTree } from "@nustackdev/ui-kit";

/** Why a slot shows no plane body. */
export type FallbackReason = "absent" | "failed" | "silent" | "protocol";

const REASONS: readonly string[] = ["absent", "failed", "silent", "protocol"];

export type Fallback = { reason: FallbackReason; error: string };

/** One cell as the explorer lists it: read-only. */
export type ExplorerCell = { id: string; name: string; classes: string[]; source: string };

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

/** The explorer's cells, off its info. */
export function coerceExplorerCells(raw: unknown): ExplorerCell[] {
	if (!Array.isArray(raw)) return [];
	const out: ExplorerCell[] = [];
	for (const e of raw) {
		const r = record(e);
		const id = typeof r.id === "string" ? r.id : "";
		if (!id) continue;
		out.push({
			id,
			name: typeof r.name === "string" ? r.name : "",
			classes: Array.isArray(r.classes) ? r.classes.map(String) : [],
			source: typeof r.source === "string" ? r.source : "",
		});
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
	if (op === "set_explorer") {
		props.explorer = p.info ?? null;
	}
}

const OPS = ["set_slot", "set_fallback", "set_explorer"] as const;

function handler(op: string): NodeHandler {
	return (ctx, payload) => ctx.update((props) => applySlotOp(props, op, payload));
}

/** The Slot node type: draws nothing, the slot component reads it by path. */
export const SlotRef: NodeEntry = {
	component: () => null,
	handlers: {
		...Object.fromEntries(OPS.map((op) => [op, handler(op)])),
		write: (ctx, payload) =>
			ctx.update((props) => applySlotOp(props, String(record(payload).op ?? ""), payload)),
	},
};

// -- Reads -------------------------------------------------------------------
//
// One prop each, so a keystroke in the editor's LOCAL re-renders none of them.

function useSlotProp<T>(path: Path, key: string): T | undefined {
	return useTree((s) => getNode(s.root, path)?.props[key] as T | undefined);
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
