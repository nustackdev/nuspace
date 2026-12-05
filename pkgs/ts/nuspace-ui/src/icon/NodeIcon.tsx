// The one place a node's or a spec's icon is drawn: the kit's `Icon`, with
// the gricon of whose it is behind the stored value (./parse.ts).
//
// Give `id` for a node (a plane or a cell), `spec` for a spec. The stored
// `icon` wins when it reads; otherwise the gricon.

import { Icon, type IconSize } from "@nustackdev/ui-kit";
import type * as React from "react";
import { nodeGricon, specGricon } from "./parse";

export type NodeIconProps = {
	/** The stored icon as it came off the wire. "", absent or junk for none. */
	icon: unknown;
	size?: IconSize;
	className?: string;
	/** What a screen reader calls it. Unset, it is decorative. */
	label?: string;
	ref?: React.Ref<HTMLElement & SVGSVGElement>;
} & ({ id: string; spec?: undefined } | { spec: string; id?: undefined });

export function NodeIcon({ icon, id, spec, ...rest }: NodeIconProps) {
	const own = typeof icon === "string" ? icon : undefined;
	const fallback = spec === undefined ? nodeGricon(id ?? "") : specGricon(spec);
	return <Icon icon={own} fallback={fallback} {...rest} />;
}
