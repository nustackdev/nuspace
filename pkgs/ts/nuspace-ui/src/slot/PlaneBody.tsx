// The body of a slot whose plane draws itself: its PlaneRef, at
// `<shell>/ui/<slot>/<run>/<plane>` (./address.ts), written by the plane's
// prog, for the run the slot draws (`drawn`, ./state.ts).
//
// A restart names a new run while the old one still shows. The old drawing
// stays until the new run's PlaneRef paints (../plane/base/ref.ts `painted`),
// then the slot swaps to it at once (./stage.ts `swapRun`), so a restart
// never blanks the plane. A run named "" (none) swaps at once; one that has
// not painted `SILENT_AFTER` in is swapped to all the same.
//
// The slot only hosts it. The PlaneRef component (wire type `Plane`, each
// shell its own face: ../plane/base/PlaneRef.tsx, ../plane/phone/PhonePlane.tsx)
// draws the plane's cells, each in a CellFrame (../cellframe), from the
// props its prog paints; until a node of that type lands the slot holds its
// skeleton. One that has not landed `SILENT_AFTER` in says `silent`
// (./Fallback.tsx): the prog runs and draws nothing, an older prog. That is
// the browser's own to say, since only its tree knows whether a PlaneRef
// came; a PlaneRef landing later takes its place. The clock runs only for a
// named run: the device names one once a kernel started it, so no run named
// ("") is a run on its way, and the slot holds its skeleton however long.

import type { Path } from "@nustackdev/ui-core";
import { NodeView, nodeAt, pathKey, useNodeSelect } from "@nustackdev/ui-kit";
import { useEffect, useMemo, useState } from "react";
import { PLANE_REF, painted } from "../plane/base/ref";
import { slotPath, uiPath, useDrawnRun } from "./address";
import { Fallback } from "./Fallback";
import type { SlotId } from "./id";
import { SlotSkeleton } from "./SlotSkeleton";
import { swapRun } from "./stage";
import { type Fallback as FallbackData, useSlotRun } from "./state";

/** How long a slot waits for its plane's PlaneRef before it says the plane draws nothing, in ms. */
export const SILENT_AFTER = 3000;

const SILENT: FallbackData = { reason: "silent", error: "" };

const isPlaneRef = (n: { type: string | null } | null) => n?.type === PLANE_REF;

export function PlaneBody({ shell, slot, plane }: { shell: Path; slot: SlotId; plane: string }) {
	const key = pathKey(shell);
	const drawnRun = useDrawnRun(shell, slot);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const run = useSlotRun(useMemo(() => slotPath(shell, slot), [key, slot]));
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const at = useMemo(() => uiPath(shell, slot, drawnRun, plane), [key, slot, drawnRun, plane]);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const next = useMemo(() => uiPath(shell, slot, run, plane), [key, slot, run, plane]);
	const ready = useNodeSelect(next, painted);
	const drawn = useNodeSelect(at, isPlaneRef);
	// The path known to draw nothing, by key: the slot says so there.
	const [silentAt, setSilentAt] = useState("");
	const atKey = pathKey(at);
	// The run named, once it painted, or at once for none: the slot swaps to
	// it. One that has not painted `SILENT_AFTER` in is swapped to anyway,
	// and said silent when no PlaneRef came.
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	useEffect(() => {
		if (run === drawnRun) return;
		if (!run || ready) {
			swapRun(shell, slot, run);
			return;
		}
		const timer = setTimeout(() => {
			if (!isPlaneRef(nodeAt(next))) setSilentAt(pathKey(next));
			swapRun(shell, slot, run);
		}, SILENT_AFTER);
		return () => clearTimeout(timer);
	}, [run, drawnRun, ready, key, slot, next]);
	useEffect(() => {
		if (drawn || !drawnRun) return;
		const timer = setTimeout(() => setSilentAt(atKey), SILENT_AFTER);
		return () => clearTimeout(timer);
	}, [drawn, drawnRun, atKey]);
	if (drawn) return <NodeView path={at} />;
	return silentAt === atKey ? <Fallback slot={slot} fallback={SILENT} /> : <SlotSkeleton />;
}
