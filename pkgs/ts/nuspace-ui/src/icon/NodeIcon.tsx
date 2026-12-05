// The one place a node's or a spec's icon is drawn: the kit's `IconMark` with
// the stored value read the scheme way (./parse.ts), and the gricon behind it.
//
// Give `id` for a node (a plane or a cell), `spec` for a spec. The stored
// `icon` wins when it reads; otherwise the gricon seeded by whose it is.

import { IconMark, type IconMarkSize } from "@nustackdev/ui-kit";
import type * as React from "react";
import { nodeIcon, specIcon } from "./parse";

export type NodeIconProps = {
	/** The stored icon as it came off the wire. "", absent or junk for none. */
	icon: unknown;
	size?: IconMarkSize;
	className?: string;
	/** What a screen reader calls it. Unset, it is decorative. */
	label?: string;
	ref?: React.Ref<HTMLElement & SVGSVGElement>;
} & ({ id: string; spec?: undefined } | { spec: string; id?: undefined });

export function NodeIcon({ icon, id, spec, size = "sm", className, label, ref }: NodeIconProps) {
	const shown = spec === undefined ? nodeIcon(icon, id ?? "") : specIcon(icon, spec);
	return <IconMark icon={shown} size={size} className={className} label={label} ref={ref} />;
}
