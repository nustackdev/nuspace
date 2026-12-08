// The one place a node's or a spec's icon is drawn: the kit's `Icon`, with
// the default of whose it is behind the stored value (./parse.ts).
//
// Give `id` for a node (a plane or a cell), `spec` for a spec. The stored
// `icon` wins when it reads; otherwise a node's gricon, or a spec's document.
//
// One sugar: the empty plane's spec (`nuverse.empty`) shuffles a gricon every
// `SHUFFLE_MS`, since the plane it makes gets a gricon of its own, unknown
// until made. With reduced motion it keeps its stored icon, still.

import { Icon, type IconSize } from "@nustackdev/ui-kit";
import type * as React from "react";
import { useEffect, useState } from "react";
import { EMPTY_SPEC } from "../sidebar/types";
import { nodeGricon, SPEC_ICON, shuffleGricon } from "./parse";

/** How often the empty plane's gricon changes, in ms. */
export const SHUFFLE_MS = 500;

export type NodeIconProps = {
	/** The stored icon as it came off the wire. "", absent or junk for none. */
	icon: unknown;
	size?: IconSize;
	className?: string;
	/** What a screen reader calls it. Unset, it is decorative. */
	label?: string;
	ref?: React.Ref<HTMLElement & SVGSVGElement>;
} & ({ id: string; spec?: undefined } | { spec: string; id?: undefined });

/** A count that steps every `SHUFFLE_MS` while `on` and motion is welcome; null otherwise. */
function useShuffle(on: boolean): number | null {
	const [tick, setTick] = useState<number | null>(null);
	useEffect(() => {
		if (!on || window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) {
			setTick(null);
			return;
		}
		setTick(0);
		const timer = window.setInterval(() => setTick((n) => (n ?? 0) + 1), SHUFFLE_MS);
		return () => window.clearInterval(timer);
	}, [on]);
	return tick;
}

export function NodeIcon({ icon, id, spec, ...rest }: NodeIconProps) {
	const tick = useShuffle(spec === EMPTY_SPEC);
	const own = typeof icon === "string" ? icon : undefined;
	const fallback = spec === undefined ? nodeGricon(id ?? "") : SPEC_ICON;
	return <Icon icon={tick === null ? own : shuffleGricon(tick)} fallback={fallback} {...rest} />;
}
