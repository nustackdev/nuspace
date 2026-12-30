// The header of a desk, across the top of the stage: its name, and Close right
// beside it. One Cell by itself on the stage has none.
//
// What is on the desk is in the sidebar and never listed here too: that is the
// one place to switch, drag, reset and close it (../sidebar/DeskRows.tsx), and
// to rename and delete the desk (../sidebar/DeskFolder.tsx).
//
// Close leaves the desk and keeps it: on to the first Page.

import { History } from "@nustackdev/nu-ui";
import { IconButton, Tooltip, TooltipContent, TooltipTrigger } from "@softstone/ui";
import { X } from "lucide-react";
import { useDesks } from "../core/desks";
import { deskHeader, deskHeaderName } from "../design";
import { deskLabel } from "./model";

export function DeskHeader({ desk }: { desk: string }) {
	const name = deskLabel(useDesks()?.[desk]?.name ?? "");
	return (
		<header className={deskHeader} data-desk-header="">
			<Tooltip overflow>
				<TooltipTrigger asChild>
					<span className={deskHeaderName}>{name}</span>
				</TooltipTrigger>
				<TooltipContent side="bottom">{name}</TooltipContent>
			</Tooltip>
			<IconButton
				variant="ghost"
				size="xs"
				aria-label={`Close ${name}`}
				tip="Close desk"
				onClick={() => History.push("/")}
			>
				<X />
			</IconButton>
		</header>
	);
}
