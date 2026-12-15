// The facts at the top of a cell's menu: what it is, and how it last ran in
// this slot. Read-only, above the actions (./Gutter.tsx).
//
// Mounted only while the menu is open, so only an open menu asks SpaceRef
// `info` (../space/info.ts), once as it mounts. Until the answer lands the
// rows are skeletons; the head is drawn at once from what the frame already
// has, the cell's live status.
//
// The last run is the one the status dot reads, so the two always agree. A
// run of an older version than the source is said in words too, not only
// in its tint: it ran something the source no longer says.

import { DropdownMenuDetail, DropdownMenuDetails, DropdownMenuLabel } from "@nustackdev/ui-kit";
import { NodeIcon } from "../icon/NodeIcon";
import { At, InfoHead, InfoLoading, RunDetails } from "../menu/InfoParts";
import type { CellState } from "../plane/base/types";
import { coerceCellInfo, type InfoAsk, useInfo } from "../space/info";

/** What a cell made from no spec is called. */
const PROGRAM = "Program";

/** The cell's facts, for the top of its menu. */
export function CellInfoBlock({
	info: ask,
	state,
	error,
}: {
	/** Who to ask about: the cell, its plane, the slot whose run. */
	info: InfoAsk;
	/** Its live status, drawn before the answer lands. */
	state: CellState;
	error: string | null;
}) {
	const cellId = ask.id;
	const answer = useInfo(ask, coerceCellInfo);
	// A late answer about another cell never shows under this one.
	const info = answer?.cellId === cellId ? answer : null;
	return (
		<>
			<InfoHead
				icon={<NodeIcon icon={info?.icon} id={cellId} />}
				title={info ? info.label || PROGRAM : null}
				state={state}
			/>
			{info ? (
				<>
					<DropdownMenuDetails>
						{info.name ? <DropdownMenuDetail label="Name">{info.name}</DropdownMenuDetail> : null}
						<DropdownMenuDetail label="Version" mono>
							v{info.version}
						</DropdownMenuDetail>
						<DropdownMenuDetail label="Edited">
							<At ts={info.modifiedAt} />
						</DropdownMenuDetail>
						<DropdownMenuDetail label="Created">
							<At ts={info.createdAt} />
						</DropdownMenuDetail>
					</DropdownMenuDetails>
					<DropdownMenuLabel>Last run</DropdownMenuLabel>
					<RunDetails run={info.run} version={info.version} error={error} none="Not run here yet" />
				</>
			) : (
				<InfoLoading />
			)}
		</>
	);
}
