// What a plane is and how it runs, and the run info a cell and a plane share.
//
// A pane's plane info ships with the pane and stays live (`set_plane_info`
// on the pane's node, ../pane/state.ts). A loaded cell's facts and run ride
// its own writes (`set_cell`, `set_cell_status`, ./types.ts). A Planes tree
// row's menu sends the sidebar's `plane.info` with the plane's id, answered
// once on the sidebar's node with the facts alone: no prog, no classes, no
// run (../sidebar/state.ts).
//
// A cell's run is its exec in the plane run this pane follows; a plane's is
// that plane run. A run's `id` is "" when there is none. Times arrive as
// epoch seconds, 0 for never, and are kept as epoch ms, null for never, the
// way the kit's RelativeTime takes them.

import type { CellState } from "./types";

/** One run, a cell's or a plane's. */
export type RunInfo = {
	/** "" for none: every other field is then empty. */
	id: string;
	/** The cell's version it ran. 0 for a plane's run, which runs no one version. */
	version: number;
	/** Who asked for it: `nav`, `reload`, ... */
	by: string;
	createdAt: number | null;
	startedAt: number | null;
	endedAt: number | null;
	/** How it ended, "" while it has not. */
	exit: string;
	error: string;
};

export type PlaneInfo = {
	planeId: string;
	/** The PlaneSpec it was made from, "" for none. */
	spec: string;
	/** That spec's label as installed, "" for none. */
	label: string;
	/** Its prog's source, "" for none. For the inspector. */
	prog: string;
	/** Its classes. For the inspector. */
	classes: string[];
	/** How many cells it holds, and how many planes sit inside it. */
	cells: number;
	children: number;
	createdAt: number | null;
	modifiedAt: number | null;
	/** The plane run this pane follows. */
	run: RunInfo;
};

function str(r: Record<string, unknown>, k: string): string {
	return typeof r[k] === "string" ? (r[k] as string) : "";
}

function int(r: Record<string, unknown>, k: string): number {
	return typeof r[k] === "number" && Number.isFinite(r[k]) ? (r[k] as number) : 0;
}

/** Epoch seconds to epoch ms, null for none. */
function stamp(r: Record<string, unknown>, k: string): number | null {
	const s = int(r, k);
	return s > 0 ? s * 1000 : null;
}

function record(raw: unknown): Record<string, unknown> {
	return raw && typeof raw === "object" && !Array.isArray(raw)
		? (raw as Record<string, unknown>)
		: {};
}

export function coerceRun(raw: unknown): RunInfo {
	const run = record(raw);
	return {
		id: str(run, "id"),
		version: int(run, "version"),
		by: str(run, "by"),
		createdAt: stamp(run, "created_at"),
		startedAt: stamp(run, "started_at"),
		endedAt: stamp(run, "ended_at"),
		exit: str(run, "exit"),
		error: str(run, "error"),
	};
}

/** A wire answer about the pane's plane, or null for one that names no plane. */
export function coercePlaneInfo(raw: unknown): PlaneInfo | null {
	const r = record(raw);
	const planeId = str(r, "plane_id");
	if (!planeId) return null;
	return {
		planeId,
		spec: str(r, "spec"),
		label: str(r, "label"),
		prog: str(r, "prog"),
		classes: Array.isArray(r.classes) ? r.classes.map(String) : [],
		cells: int(r, "cells"),
		children: int(r, "children"),
		createdAt: stamp(r, "created_at"),
		modifiedAt: stamp(r, "modified_at"),
		run: coerceRun(r.run),
	};
}

/** Exits that read failed: raised, or lost with a crashed kernel. */
const FAILED_EXITS = ["failed", "lost"];
/** Exits that read stopped: asked to end, one way or another. */
const STOPPED_EXITS = ["interrupted", "killed", "cancelled", "revoked"];

/**
 * A run as a state, the way a cell's status reads its exec (the server's
 * `_ENDED`): none is idle, not started is starting, started and not ended
 * is running; ended, failed or lost is failed, interrupted, killed,
 * cancelled or revoked is stopped, ok is idle.
 */
export function runState(run: RunInfo): CellState {
	if (!run.id) return "idle";
	if (run.endedAt === null) return run.startedAt === null ? "starting" : "running";
	if (FAILED_EXITS.includes(run.exit)) return "failed";
	if (STOPPED_EXITS.includes(run.exit)) return "stopped";
	return "idle";
}
