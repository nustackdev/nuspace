// The retired PaneRef node, kept while the plane editor (../plane/Plane.tsx)
// still reads it; the PlaneRef's props, the Slot node and the space store
// replace it. It mirrored the retired `nuspace/web/ui/viewer/ref.py` `PaneRef`.
//
// Everything one pane shows lives on its own node, and the pane reads that
// node and nothing else: its header, its `...` and its body. Five writes land
// here, each from its own watch on the server, so each keeps beside the
// others and any order is fine:
//
//   set_head    title, icon, system, editable, width, viewer. Clears an absent
//   set_order   which cells show, in order, with their names, and the layout
//               drawing them (../plane/types.ts `coerceLayout`). Drops what
//               is kept of a cell it no longer lists
//   set_cell    one cell's contents: source, draws, classes
//   set_cell_status one cell's state, kept by cell id and folded into the cells
//   set_trail   the planes above, top first
//   set_targets the answer to a `cell.targets` ask: where a cell can go
//               (../plane/transfer.ts). Null while asked and not answered
//   set_cell_info the answer to a `cell.info` ask: what one cell is and how
//               it last ran (../plane/info.ts). Null while asked
//   set_plane_info the same for `plane.info`, about the pane's own plane
//   set_absent  why there is nothing to draw. Stands in for the head
//   set_follow  whether the body follows its end (./scroll.ts)
//   scroll      one shot: the body to its top, end or a cell. A command
//               whose seq is the one held already is a replay, dropped
//
// So a rename reships the head and never a cell's source, and a cell edit
// reships that one cell and never the head.
//
// The pane's editor state (caret, selection, the slash menu, ...) is the
// node's LOCAL slot (../plane/state.ts), so one pane's keystroke touches no
// other pane's node. `set_order` prunes it of cells that went.
//
// The node comes with the first write and goes with the server's erase when
// the pane closes. The browser drops it itself first, on the route change
// (../core/stage.ts `settlePanes`): both are safe, and the browser one does
// not wait a round trip.

import type { Path, Props } from "@nustackdev/ui-core";
import { getNode } from "@nustackdev/ui-core";
import { nodeAt, tree, useTree } from "@nustackdev/ui-kit";
import { LOCAL, localOf } from "../core/local";
import { type EditorState, EMPTY_EDITOR, pruneEditor } from "../plane/state";
import { coerceTargets, type Target } from "../plane/transfer";
import {
	type AbsentReason,
	type Cell,
	type CellStatus,
	type Crumb,
	coerceAbsent,
	coerceCells,
	coerceHead,
	coerceLayout,
	coerceMeta,
	coerceStatus,
	coerceTrail,
	type LayoutRow,
	type PaneHead,
} from "../plane/types";
import type { SlotId } from "../slot/id";
import { type CellInfo, coerceCellInfo, coercePlaneInfo, type PlaneInfo } from "../space/info";
import { coerceFollow, coerceScroll, type Follow, type ScrollCommand } from "./scroll";

/** The segment every pane hangs under, below the viewer. `PANES` in `nuspace/web/ui/utils.py`. */
export const PANES = "panes";

/** Where the pane `pane` lives, under the stage (the ViewerRef node). */
export function panePath(stagePath: Path, pane: SlotId): Path {
	return [...stagePath, PANES, pane];
}

/** The id of the pane whose node is at `path` (`panePath`'s last segment). */
export function paneIdAt(path: Path): SlotId {
	return path[path.length - 1] ?? "";
}

// -- The write handler's body ------------------------------------------------
//
// The wire halves are kept as they land: `order` (ids and names, the one
// authority on which cells show), `byId` (each cell's contents), `statuses`
// (each cell's state) and `rawLayout`. `cells` and `layout`, what every
// reader takes, are derived from them after each of those writes. Any order
// is fine: a cell's contents or status may land before the order lists it
// (kept, not drawn), and the order drops what it no longer lists.

/** A cell's contents as `set_cell` ships them: everything but its name and status. */
type CellBody = Omit<Cell, "name" | "status">;

type OrderEntry = { id: string; name: string };

function coerceOrder(raw: unknown): OrderEntry[] {
	const out: OrderEntry[] = [];
	for (const e of Array.isArray(raw) ? raw : []) {
		if (!e || typeof e !== "object") continue;
		const r = e as Record<string, unknown>;
		const id = typeof r.id === "string" ? r.id : "";
		if (id) out.push({ id, name: typeof r.name === "string" ? r.name : "" });
	}
	return out;
}

function coerceBody(raw: unknown): CellBody | null {
	const [c] = coerceCells([raw]);
	if (!c) return null;
	const { name: _name, status: _status, ...body } = c;
	return body;
}

const IDLE = (id: string): CellStatus => ({ cell_id: id, state: "idle", error: null });

/**
 * `cells` and `layout` again from the kept halves: the ordered ids whose
 * contents landed, each with its name and status. A cell whose inputs did
 * not move keeps its object, so a write to one cell re-renders no other.
 * Before any order lands there are no cells (null to the readers).
 */
function derive(props: Props): void {
	const order = (props.order as OrderEntry[] | undefined) ?? [];
	const byId = (props.byId as Record<string, CellBody> | undefined) ?? {};
	const statuses = (props.statuses as Record<string, CellStatus> | undefined) ?? {};
	// The first time, nothing is drawn until every listed cell's contents
	// landed: a plane opening never flashes as empty or half drawn.
	if (props.cells === undefined && !order.every(({ id }) => byId[id])) return;
	const before = new Map(((props.cells as Cell[] | undefined) ?? []).map((c) => [c.id, c]));
	const cells: Cell[] = [];
	for (const { id, name } of order) {
		const body = byId[id];
		if (!body) continue;
		const status = statuses[id] ?? IDLE(id);
		const was = before.get(id);
		const same =
			was &&
			was.name === name &&
			was.source === body.source &&
			was.draws === body.draws &&
			was.classes === body.classes &&
			was.status.state === status.state &&
			was.status.error === status.error;
		cells.push(same ? was : { ...body, name, status });
	}
	props.cells = cells;
	props.layout = coerceLayout(props.rawLayout, cells);
}

/** Keep only the entries of `rec` whose key `live` holds. */
function only<T>(rec: Record<string, T> | undefined, live: Set<string>): Record<string, T> {
	const out: Record<string, T> = {};
	for (const [k, v] of Object.entries(rec ?? {})) if (live.has(k)) out[k] = v;
	return out;
}

/** Apply one inbound payload to a pane node's props. Pure, so it is testable. */
export function applyPaneWrite(props: Props, payload: unknown): void {
	const p = (payload ?? {}) as Record<string, unknown>;
	const op = String(p.op ?? "");

	if (op === "set_head") {
		props.head = coerceHead(p);
		props.absent = undefined;
		return;
	}

	if (op === "set_order") {
		const order = coerceOrder(p.cells);
		const live = new Set(order.map((c) => c.id));
		props.order = order;
		props.rawLayout = p.layout;
		props.byId = only(props.byId as Record<string, CellBody> | undefined, live);
		props.statuses = only(props.statuses as Record<string, CellStatus> | undefined, live);
		derive(props);
		props[LOCAL] = pruneEditor(localOf<EditorState>(props, EMPTY_EDITOR), live);
		return;
	}

	if (op === "set_cell") {
		const body = coerceBody(p.cell);
		if (!body) return;
		props.byId = {
			...((props.byId as Record<string, CellBody> | undefined) ?? {}),
			[body.id]: body,
		};
		derive(props);
		return;
	}

	if (op === "set_cell_status") {
		const st = coerceStatus(p.status);
		if (!st?.cell_id) return;
		const kept = (props.statuses as Record<string, CellStatus> | undefined) ?? {};
		props.statuses = { ...kept, [st.cell_id]: st };
		derive(props);
		return;
	}

	if (op === "set_trail") {
		props.trail = coerceTrail(p.trail);
		return;
	}

	if (op === "set_absent") {
		const reason = coerceAbsent(p.reason);
		if (!reason) return;
		props.absent = reason;
		props.head = undefined;
		props[LOCAL] = EMPTY_EDITOR;
		return;
	}

	if (op === "set_targets") {
		props.targets = coerceTargets(p.planes);
		return;
	}

	if (op === "set_cell_info") {
		props.cellInfo = coerceCellInfo(p.info);
		return;
	}

	if (op === "set_plane_info") {
		props.planeInfo = coercePlaneInfo(p.info);
		return;
	}

	if (op === "set_follow") {
		props.follow = coerceFollow(p.follow);
		return;
	}

	if (op === "scroll") {
		const cmd = coerceScroll(p);
		if (!cmd || (props.scroll as ScrollCommand | undefined)?.seq === cmd.seq) return;
		props.scroll = cmd;
	}
}

/** Keep on the node that the command `seq` was applied, so it never applies again. */
export function markScrolled(path: Path, seq: string): void {
	if (nodeAt(path)?.props.scrolled === seq) return;
	tree.getState().setProps(path, { scrolled: seq });
}

// -- Optimistic patches --------------------------------------------------------

/**
 * Merge `meta` into the pane's settings, locally. The optimistic half of a
 * `plane.web` or `plane.icon`: the switch moves now, and the server's next
 * `set_head` replaces the head with what it actually stored.
 */
export function patchPaneMeta(path: Path, meta: Record<string, unknown>): void {
	const head = nodeAt(path)?.props.head as PaneHead | undefined;
	if (!head) return;
	tree.getState().setProps(path, {
		head: { ...head, meta: coerceMeta({ ...head.meta, ...meta }) },
	});
}

/** Set the pane's title, locally. The optimistic half of a `plane.rename`, like `patchPaneMeta`. */
export function patchPaneTitle(path: Path, title: string): void {
	const head = nodeAt(path)?.props.head as PaneHead | undefined;
	if (!head || head.title === title) return;
	tree.getState().setProps(path, { head: { ...head, title } });
}

/** Forget the last answer to `cell.targets`, locally, as a new ask goes out: loading until it lands. */
export function clearPaneTargets(path: Path): void {
	if (nodeAt(path)) tree.getState().setProps(path, { targets: null });
}

/** Forget the last answer to `cell.info`, locally, as a new ask goes out: loading until it lands. */
export function clearPaneCellInfo(path: Path): void {
	if (nodeAt(path)) tree.getState().setProps(path, { cellInfo: null });
}

/**
 * Forget the last answer to `plane.info`, locally, as a new ask goes out:
 * loading until it lands. On a pane's node, or the sidebar's.
 */
export function clearPanePlaneInfo(path: Path): void {
	if (nodeAt(path)) tree.getState().setProps(path, { planeInfo: null });
}

// -- Reads -------------------------------------------------------------------
//
// One prop each, so a keystroke in the pane's editor state re-renders none
// of their readers.

function usePaneProp<T>(path: Path, key: string): T | undefined {
	return useTree((s) => getNode(s.root, path)?.props[key] as T | undefined);
}

/** The pane's head. Null until it lands, and while the pane is absent. */
export function usePaneHead(path: Path): PaneHead | null {
	return usePaneProp<PaneHead>(path, "head") ?? null;
}

/** The pane's cells with their statuses, in order. Null until they land. */
export function usePaneCells(path: Path): Cell[] | null {
	return usePaneProp<Cell[]>(path, "cells") ?? null;
}

/** How the pane's cells are drawn, as the last `set_order` shipped it, against the cells landed. Null until it lands. */
export function usePaneLayout(path: Path): LayoutRow[] | null {
	return usePaneProp<LayoutRow[]>(path, "layout") ?? null;
}

/** The layout on the pane at `path` as it is now, outside render: a drag reads its target's. */
export function paneLayout(path: Path): LayoutRow[] | null {
	return (nodeAt(path)?.props.layout as LayoutRow[] | undefined) ?? null;
}

/** The last answer to `cell.targets` on the pane at `path`, outside render. Null while none landed. */
export function paneTargets(path: Path): Target[] | null {
	return (nodeAt(path)?.props.targets as Target[] | undefined) ?? null;
}

const NO_TRAIL: Crumb[] = [];

/** The planes above the pane's, top first. Empty until it lands. */
export function usePaneTrail(path: Path): Crumb[] {
	return usePaneProp<Crumb[]>(path, "trail") ?? NO_TRAIL;
}

/** The answer to the last `cell.targets` ask. Null while none has landed since. */
export function usePaneTargets(path: Path): Target[] | null {
	return usePaneProp<Target[]>(path, "targets") ?? null;
}

/**
 * The answer to the last `cell.info` ask, when it is about `cellId`. Null
 * while none has landed since, and for an answer about another cell: a late
 * one for a menu closed since never shows under the next.
 */
export function useCellInfo(path: Path, cellId: string): CellInfo | null {
	return useTree((s) => {
		const info = getNode(s.root, path)?.props.cellInfo as CellInfo | null | undefined;
		return info?.cellId === cellId ? info : null;
	});
}

/** The answer to the last `plane.info` ask, on a pane's node or the sidebar's. Null while none has landed since. */
export function usePlaneInfo(path: Path): PlaneInfo | null {
	return usePaneProp<PlaneInfo>(path, "planeInfo") ?? null;
}

/** Whether the pane's body follows its end. "none" until told. */
export function usePaneFollow(path: Path): Follow {
	return usePaneProp<Follow>(path, "follow") ?? "none";
}

/** The newest one shot scroll command, null for none. */
export function usePaneScroll(path: Path): ScrollCommand | null {
	return usePaneProp<ScrollCommand>(path, "scroll") ?? null;
}

/** The seq of the command applied last, null for none. */
export function usePaneScrolled(path: Path): string | null {
	return usePaneProp<string>(path, "scrolled") ?? null;
}

/** Why the pane has nothing to draw, null when it has (or has not heard yet). */
export function usePaneAbsent(path: Path): AbsentReason | null {
	return usePaneProp<AbsentReason>(path, "absent") ?? null;
}
