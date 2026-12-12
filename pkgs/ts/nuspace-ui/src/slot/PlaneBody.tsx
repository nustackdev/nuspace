// The body of a slot whose plane draws itself: its PlaneRef, at
// `<shell>/ui/<slot>/<plane>` (./address.ts), written by the plane's prog.
//
// The slot only hosts it. The PlaneRef component (wire type `Plane`) draws
// the plane's cells, each in a CellFrame (../cellframe), from the props its
// prog paints; until a node of that type lands the slot holds its skeleton,
// and a prog that never draws one gets the device's `silent` fallback
// (./Fallback.tsx).

import type { Path } from "@nustackdev/ui-core";
import { NodeView, pathKey, useNode } from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { uiPath } from "./address";
import type { SlotId } from "./id";
import { SlotSkeleton } from "./SlotSkeleton";

/** The PlaneRef's wire type. */
export const PLANE_REF = "Plane";

export function PlaneBody({ shell, slot, plane }: { shell: Path; slot: SlotId; plane: string }) {
	const key = pathKey(shell);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const at = useMemo(() => uiPath(shell, slot, plane), [key, slot, plane]);
	const drawn = useNode(at).type === PLANE_REF;
	return drawn ? <NodeView path={at} /> : <SlotSkeleton />;
}
