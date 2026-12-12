// The facts at the top of a cell's menu: what it is, and how it last ran in
// this pane. Read-only, above the actions (./Gutter.tsx).
//
// Read off the cell as the pane holds it: a loaded cell carries its node row
// and its exec in this pane's run, kept live, so nothing is asked as the
// menu opens. This is the one place a cell's status shows. A cell the
// plane's prog does not drive in this pane is a bare row: its name, and
// that it is not loaded, nothing else.
//
// A run of an older version than the source is said in words too, not only
// in its tint: it ran something the source no longer says.

import { DropdownMenuDetail, DropdownMenuDetails, DropdownMenuLabel } from "@nustackdev/ui-kit";
import { NodeIcon } from "../../icon/NodeIcon";
import { At, InfoHead, RunDetails } from "../InfoParts";
import type { Cell, CellSpec } from "../types";

/** What a cell made from no spec is called. */
const PROGRAM = "Program";

/** The cell's facts, for the top of its menu. */
export function CellInfoBlock({
	cell,
	spec,
}: {
	cell: Cell;
	/** The installed spec it was made from, for its label and icon. Left out for none. */
	spec?: CellSpec;
}) {
	const icon = <NodeIcon icon={cell.icon || spec?.icon} id={cell.id} />;
	if (!cell.loaded) {
		return (
			<>
				<InfoHead icon={icon} title={cell.name || PROGRAM} state={null} />
				<p className="px-2 pb-1.5 text-xs text-text-muted">
					Not loaded: the plane does not run it in this pane
				</p>
			</>
		);
	}
	return (
		<>
			<InfoHead icon={icon} title={spec?.label || PROGRAM} state={cell.status.state} />
			<DropdownMenuDetails>
				{cell.name ? <DropdownMenuDetail label="Name">{cell.name}</DropdownMenuDetail> : null}
				<DropdownMenuDetail label="Version" mono>
					v{cell.version}
				</DropdownMenuDetail>
				<DropdownMenuDetail label="Edited">
					<At ts={cell.modifiedAt} />
				</DropdownMenuDetail>
				<DropdownMenuDetail label="Created">
					<At ts={cell.createdAt} />
				</DropdownMenuDetail>
			</DropdownMenuDetails>
			<DropdownMenuLabel>Last run</DropdownMenuLabel>
			{cell.run ? (
				<RunDetails
					run={cell.run}
					version={cell.version}
					error={cell.status.error}
					none="Not run in this pane yet"
				/>
			) : (
				<p className="px-2 pb-1.5 text-xs text-text-muted">Not run in this pane yet</p>
			)}
		</>
	);
}
