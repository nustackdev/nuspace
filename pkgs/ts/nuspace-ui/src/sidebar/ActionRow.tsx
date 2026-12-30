// The action row, "New page", "New desk" and "Show more": the one row (./SidebarRow.tsx)
// as a button, its icon, a `+` unless told otherwise, its label, and its shortcut
// when it has one.

import { type LucideIcon, Plus } from "lucide-react";
import type * as React from "react";
import { sidebarIcon } from "../design";
import { SidebarRow } from "./SidebarRow";

export function ActionRow({
	rowKey,
	label,
	icon: Icon = Plus,
	keys,
	depth,
	drop,
	className,
	onClick,
}: {
	/** What the body's focus addresses it by. */
	rowKey: string;
	label: string;
	icon?: LucideIcon;
	/** Its shortcut by key name, shown at the row's end. */
	keys?: readonly string[];
	/** How deep it is in the tree, for one that is in it. */
	depth?: number;
	/** What makes it one to drop on. */
	drop?: React.HTMLAttributes<HTMLDivElement>;
	className?: string;
	onClick: () => void;
}) {
	return (
		<SidebarRow
			rowKey={rowKey}
			icon={<Icon aria-hidden="true" className={sidebarIcon(false)} />}
			label={label}
			depth={depth}
			trailing={keys ? { shortcut: keys } : undefined}
			drag={drop}
			className={className}
			onClick={onClick}
		/>
	);
}
