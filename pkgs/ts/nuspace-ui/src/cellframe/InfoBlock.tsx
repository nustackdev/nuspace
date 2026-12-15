// The facts at the top of a cell's menu: what it is, and how it last ran in
// this slot. Read-only, above the actions (./Gutter.tsx).
//
// Mounted only while the menu is open, so only an open menu asks: SpaceRef
// `info` (../space/info.ts), once as it mounts, for the facts that do not
// move while it is open, and the cell's exec in the slot's run, held while
// it is open (../space/store.ts). A drawn cell is one run, so the run is the
// one key it holds: its node and its entry are the ones the run row names,
// held from there. So its icon, its name and its status follow a rename or
// a restart made anywhere.
// Until the answer lands the rows are skeletons; the head draws as its rows
// land.
//
// The last run is the one the status dot reads, so the two always agree. A
// run of an older version than the source is said in words too, not only
// in its tint: it ran something the source no longer says.

import { DropdownMenuDetail, DropdownMenuDetails, DropdownMenuLabel } from "@nustackdev/ui-kit";
import { NodeIcon } from "../icon/NodeIcon";
import { At, InfoHead, InfoLoading, RunDetails } from "../menu/InfoParts";
import { coerceCellInfo, type InfoAsk, useInfo } from "../space/info";
import { useEntry, useNode, useRun } from "../space/store";

/** What a cell made from no spec is called. */
const PROGRAM = "Program";

/** The cell's facts, for the top of its menu. */
export function CellInfoBlock({
	info: ask,
	run,
}: {
	/** Who to ask about: the cell, its plane, the slot whose run. */
	info: InfoAsk;
	/** Its exec in the slot's run, as the runs table keys it ("" for no run yet). */
	run: string;
}) {
	const cellId = ask.id;
	const answer = useInfo(ask, coerceCellInfo);
	// The run first; the node and the entry it names follow from its row.
	const exec = useRun(run || null);
	const node = useNode(exec?.node || null);
	const entry = useEntry(exec?.entry || null);
	// A late answer about another cell never shows under this one.
	const info = answer?.cellId === cellId ? answer : null;
	const name = entry?.name || info?.name || "";
	return (
		<>
			<InfoHead
				icon={<NodeIcon icon={node?.icon ?? info?.icon} id={cellId} />}
				title={info ? info.label || PROGRAM : null}
				state={exec?.state ?? (run ? null : "idle")}
			/>
			{info ? (
				<>
					<DropdownMenuDetails>
						{name ? <DropdownMenuDetail label="Name">{name}</DropdownMenuDetail> : null}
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
					<RunDetails
						run={info.run}
						version={info.version}
						error={exec?.error || null}
						none="Not run here yet"
					/>
				</>
			) : (
				<InfoLoading />
			)}
		</>
	);
}
