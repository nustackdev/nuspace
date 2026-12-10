// The plane's icon on its own crumb in the pane header, and the way to change it.
//
// Always there: the plane's own `meta.icon`, the same one the sidebar shows,
// else the gricon of its id. Removing it puts the gricon back. A click, or
// Enter on it, opens the picker anchored on it; that is its only job. Every
// plane the web viewer draws has this, editable or not: like the name, the
// icon is not one of its cells. Where the plane takes no icon (an inspector
// or absent pane) the header draws the bare icon instead.

import {
	IconButton,
	IconPickerContent,
	Popover,
	PopoverTrigger,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@nustackdev/ui-kit";
import { useState } from "react";
import { paneHeaderIcon } from "../design";
import { NodeIcon } from "../icon/NodeIcon";
import { RECENT_ICONS } from "../icon/parse";

export function HeaderIcon({
	value,
	id,
	onChange,
}: {
	/** The plane's `meta.icon`. */
	value: unknown;
	/** The plane's id: what its gricon is seeded by. */
	id: string;
	/** A stored spelling. */
	onChange: (icon: string) => void;
}) {
	const [open, setOpen] = useState(false);
	const set = (next: string) => {
		setOpen(false);
		onChange(next);
	};

	return (
		<Popover open={open} onOpenChange={setOpen}>
			<Tooltip>
				<TooltipTrigger asChild>
					<PopoverTrigger asChild>
						<IconButton
							variant="ghost"
							size="xs"
							aria-label="Change icon"
							className={paneHeaderIcon}
							draggable={false}
						>
							<NodeIcon icon={value} id={id} size="md" />
						</IconButton>
					</PopoverTrigger>
				</TooltipTrigger>
				<TooltipContent side="bottom">Change icon</TooltipContent>
			</Tooltip>
			<IconPickerContent
				value={typeof value === "string" ? value : ""}
				onPick={set}
				onRemove={() => set("")}
				recentKey={RECENT_ICONS}
				side="bottom"
				align="start"
			/>
		</Popover>
	);
}
