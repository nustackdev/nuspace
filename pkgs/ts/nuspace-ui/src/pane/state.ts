// The PaneRef node: one open pane, at `<viewer>/panes/<pane id>`. Mirrors
// `nuspace/web/ui/viewer/ref.py` `PaneRef`.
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
//   set_loaded  which cells the plane's prog drives in the pane's run. The
//               rest of the order are bare rows by name. Drops what is kept
//               of a cell that left
//   set_cell    one loaded cell's node row: source, fabrics, classes, ...
//   set_cell_status one loaded cell's state and run info, kept by cell id and
//               folded into the cells (shown in its info, nowhere else)
//   set_trail   the planes above, top first
//   set_targets the answer to a `cell.targets` ask: where a cell can go
//               (../plane/transfer.ts). Null while asked and not answered
//   set_plane_info the pane's plane: its facts, counts and run, kept live
//   set_absent  why there is nothing to draw. Stands in for the head
//   set_follow  whether the body follows its end (./scroll.ts)
//   scroll      one shot: the body to its top, end or a cell. A command
//               whose seq is the one held already is a replay, dropped
//
// So a rename reships the head and never a cell's source, a cell edit
// reships that one cell and never the head, and a cell the plane's prog does
// not drive costs nothing but its name.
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
import { coercePlaneInfo, type PlaneInfo } from "../plane/info";
import { type EditorState, EMPTY_EDITOR, pruneEditor } from "../plane/state";
import { coerceTargets, type Target } from "../plane/transfer";
import {
	type AbsentReason,
	bareCell,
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
	type Layout,
	type PaneHead,
} from "../plane/types";
import type { PaneId } from "./id";
import { coerceFollow, coerceScroll, type Follow, type ScrollCommand } from "./scroll";

/** The segment every pane hangs under, below the viewer. `PANES` in `nuspace/web/ui/utils.py`. */
export const PANES = "panes";

/** Where the pane `pane` lives, under the stage (the ViewerRef node). */
export function panePath(stagePath: Path, pane: PaneId): Path {
	return [...stagePath, PANES, pane];
}

/** The id of the pane whose node is at `path` (`panePath`'s last segment). */
export function paneIdAt(path: Path): PaneId {
	return path[path.length - 1] ?? "";
}

// -- The write handler's body ------------------------------------------------
//
// The wire halves are kept as they land: `order` (ids and names, the one
// authority on which cells show), `loaded` (which of them the plane's prog
// drives), `byId` (each loaded cell's row), `statuses` (each loaded cell's
// state and run) and `rawLayout`. `cells` and `layout`, what every reader
// takes, are derived from them after each of those writes. Any order is
// fine: a row or a status may land before the order or the loaded set lists
// it (kept, not drawn), and the loaded set drops what it no longer lists.

/** A loaded cell's row as `set_cell` ships it: everything but its name, status and run. */
type CellBody = Omit<Cell, "name" | "status" | "run" | "loaded">;

/** A loaded cell's status as `set_cell_status` ships it. */
type Said = Pick<Cell, "status" | "run">;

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
	const { name: _name, status: _status, run: _run, loaded: _loaded, ...body } = c;
	return body;
}

function coerceSaid(raw: unknown): (Said & { id: string }) | null {
	const st = coerceStatus(raw);
	if (!st?.cell_id) return null;
	const [c] = coerceCells([{ id: st.cell_id, status: raw, run: (raw as { run?: unknown }).run }]);
	return { id: st.cell_id, status: st, run: c?.run ?? null };
}

function coerceIds(raw: unknown): string[] {
	return Array.isArray(raw) ? raw.filter((x): x is string => typeof x === "string") : [];
}

const IDLE = (id: string): CellStatus => ({ cell_id: id, state: "idle", error: null });

/** Whether two cells draw the same: every field but the object. */
function same(a: Cell, b: Cell): boolean {
	return (
		a.name === b.name &&
		a.loaded === b.loaded &&
		a.source === b.source &&
		a.draws === b.draws &&
		a.classes === b.classes &&
		a.spec === b.spec &&
		a.icon === b.icon &&
		a.meta === b.meta &&
		a.version === b.version &&
		a.modifiedAt === b.modifiedAt &&
		a.status.state === b.status.state &&
		a.status.error === b.status.error &&
		a.run === b.run
	);
}

/**
 * `cells` and `layout` again from the kept halves: every ordered id, a
 * loaded one with its row and status, any other a bare row by name. A cell
 * whose inputs did not move keeps its object, so a write to one cell
 * re-renders no other. Before the order and the loaded set land, and the
 * first time until every loaded cell's row landed, there are no cells (null
 * to the readers): a plane opening never flashes bare rows for cells about
 * to draw.
 */
function derive(props: Props): void {
	const order = props.order as OrderEntry[] | undefined;
	const loadedIds = props.loaded as string[] | undefined;
	if (!order || !loadedIds) return;
	const loaded = new Set(loadedIds);
	const byId = (props.byId as Record<string, CellBody> | undefined) ?? {};
	const statuses = (props.statuses as Record<string, Said> | undefined) ?? {};
	if (props.cells === undefined && !order.every(({ id }) => !loaded.has(id) || byId[id])) return;
	const before = new Map(((props.cells as Cell[] | undefined) ?? []).map((c) => [c.id, c]));
	const cells: Cell[] = [];
	for (const { id, name } of order) {
		const body = loaded.has(id) ? byId[id] : undefined;
		const said = statuses[id];
		const now: Cell = body
			? { ...body, name, loaded: true, status: said?.status ?? IDLE(id), run: said?.run ?? null }
			: bareCell(id, name);
		const was = before.get(id);
		cells.push(was && same(was, now) ? was : now);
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
		derive(props);
		props[LOCAL] = pruneEditor(localOf<EditorState>(props, EMPTY_EDITOR), live);
		return;
	}

	if (op === "set_loaded") {
		const ids = coerceIds(p.cells);
		const live = new Set(ids);
		props.loaded = ids;
		props.byId = only(props.byId as Record<string, CellBody> | undefined, live);
		props.statuses = only(props.statuses as Record<string, Said> | undefined, live);
		derive(props);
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
		const said = coerceSaid(p.status);
		if (!said) return;
		const kept = (props.statuses as Record<string, Said> | undefined) ?? {};
		props.statuses = { ...kept, [said.id]: { status: said.status, run: said.run } };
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

/**
 * Forget the last answer to the sidebar's `plane.info`, locally, as a new
 * ask goes out: loading until it lands. A pane's info is shipped unasked.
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

/** The pane's cells in order, loaded or bare. Null until they land. */
export function usePaneCells(path: Path): Cell[] | null {
	return usePaneProp<Cell[]>(path, "cells") ?? null;
}

/** How the pane's cells are drawn, as the last `set_order` shipped it, against the cells landed. Null until it lands. */
export function usePaneLayout(path: Path): Layout | null {
	return usePaneProp<Layout>(path, "layout") ?? null;
}

/** The layout on the pane at `path` as it is now, outside render: a drag reads its target's. */
export function paneLayout(path: Path): Layout | null {
	return (nodeAt(path)?.props.layout as Layout | undefined) ?? null;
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

/** The plane's info on a pane's node (shipped with it), or the sidebar's last answer. Null until it lands. */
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
