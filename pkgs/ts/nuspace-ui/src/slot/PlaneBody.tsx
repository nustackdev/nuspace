// The body of a slot whose plane draws itself: its PlaneRef, at
// `<shell>/ui/<slot>/<plane>` (./address.ts), written by the plane's prog.
//
// The slot only hosts it. The PlaneRef component (wire type `Plane`, each
// shell its own face: ../plane/PlaneRef.tsx, ../plane/phone/PhonePlane.tsx)
// draws the plane's cells, each in a CellFrame (../cellframe), from the
// props its prog paints; until a node of that type lands the slot holds its
// skeleton. One that has not landed `SILENT_AFTER` in says `silent`
// (./Fallback.tsx): the prog runs and draws nothing, an older prog. That is
// the browser's own to say, since only its tree knows whether a PlaneRef
// came; a PlaneRef landing later takes its place.

import type { Path } from "@nustackdev/ui-core";
import { NodeView, pathKey, useNode } from "@nustackdev/ui-kit";
import { useEffect, useMemo, useState } from "react";
import { PLANE_REF } from "../plane/ref";
import { uiPath } from "./address";
import { Fallback } from "./Fallback";
import type { SlotId } from "./id";
import { SlotSkeleton } from "./SlotSkeleton";
import type { Fallback as FallbackData } from "./state";

/** How long a slot waits for its plane's PlaneRef before it says the plane draws nothing, in ms. */
export const SILENT_AFTER = 3000;

const SILENT: FallbackData = { reason: "silent", error: "" };

export function PlaneBody({ shell, slot, plane }: { shell: Path; slot: SlotId; plane: string }) {
	const key = pathKey(shell);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const at = useMemo(() => uiPath(shell, slot, plane), [key, slot, plane]);
	const drawn = useNode(at).type === PLANE_REF;
	const [silent, setSilent] = useState(false);
	// biome-ignore lint/correctness/useExhaustiveDependencies: a new path waits again.
	useEffect(() => {
		setSilent(false);
		if (drawn) return;
		const timer = setTimeout(() => setSilent(true), SILENT_AFTER);
		return () => clearTimeout(timer);
	}, [drawn, at]);
	if (drawn) return <NodeView path={at} />;
	return silent ? <Fallback slot={slot} fallback={SILENT} /> : <SlotSkeleton />;
}
