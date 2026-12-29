// The action row, "New page" and "Add a page": the one row (./SidebarRow.tsx)
// as a button, its icon, a `+` unless told otherwise, its label, and its shortcut
// when it has one.

import { type LucideIcon, Plus } from "lucide-react";
import { sidebarIcon } from "../design";
import { SidebarRow } from "./SidebarRow";

export function ActionRow({
	rowKey,
	label,
	icon: Icon = Plus,
	keys,
	onClick,
}: {
	/** What the body's focus addresses it by. */
	rowKey: string;
	label: string;
	icon?: LucideIcon;
	/** Its shortcut by key name, shown at the row's end. */
	keys?: readonly string[];
	onClick: () => void;
}) {
	return (
		<SidebarRow
			rowKey={rowKey}
			icon={<Icon aria-hidden="true" className={sidebarIcon(false)} />}
			label={label}
			trailing={keys ? { shortcut: keys } : undefined}
			onClick={onClick}
		/>
	);
}
