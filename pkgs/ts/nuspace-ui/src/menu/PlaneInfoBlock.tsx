// A plane's facts, read-only, in two parts, each about one thing:
//
//   plane facts  what the plane is: the spec it was made from, how many
//                cells and planes it holds, when it was edited and made
//   run facts    how it runs in this slot: the state, then the run's rows
//
// The plane menu (../menu/PlaneMenuItems.tsx) puts the first under its head
// and the second in its run group, on the phone too.
//
// Both read the answer to one SpaceRef `info` ask (../space/info.ts), asked
// for as the menu opens and handed in; until it lands they are skeletons. A
// slot's menu asks with its slot, so the answer carries the run; a Planes
// tree row asks with none, and hears the facts alone.

import {
	DropdownMenuDetail,
	DropdownMenuDetails,
	DropdownMenuLabel,
	StatusDot,
} from "@nustackdev/ui-kit";
import type * as React from "react";
import { CELL_STATUS } from "../design";
import { type PlaneInfo, runState } from "../space/info";
import { At, InfoLoading, RunDetails } from "./InfoParts";

/** What a plane made from no spec is called. */
const PLANE = "Plane";

type LabelPart = React.ComponentType<{ className?: string; children?: React.ReactNode }>;

/** What the plane is: its spec, its cells and planes, when it was edited and made. */
export function PlaneFacts({
	info,
	planeId,
}: {
	/** The answer, null while it is on its way. */
	info: PlaneInfo | null;
	/** The plane it is about: an answer about another (a late one) reads as loading. */
	planeId?: string;
}) {
	if (!info || (planeId !== undefined && info.planeId !== planeId)) return <InfoLoading />;
	return (
		<DropdownMenuDetails>
			<DropdownMenuDetail label="Spec">{info.label || PLANE}</DropdownMenuDetail>
			<DropdownMenuDetail label="Cells" mono>
				{info.cells}
			</DropdownMenuDetail>
			{info.children > 0 ? (
				<DropdownMenuDetail label="Planes" mono>
					{info.children}
				</DropdownMenuDetail>
			) : null}
			<DropdownMenuDetail label="Edited">
				<At ts={info.modifiedAt} />
			</DropdownMenuDetail>
			<DropdownMenuDetail label="Created">
				<At ts={info.createdAt} />
			</DropdownMenuDetail>
		</DropdownMenuDetails>
	);
}

/** How the plane runs in this slot: "Run" with its state, then the run's rows. */
export function RunFacts({
	info,
	Label = DropdownMenuLabel,
}: {
	/** The answer, null while it is on its way. */
	info: PlaneInfo | null;
	/** The menu's label part, a dropdown's unless given. */
	Label?: LabelPart;
}) {
	const token = info ? CELL_STATUS[runState(info.run)] : null;
	return (
		<>
			<Label className="flex items-center gap-2">
				<span className="flex-1">Run</span>
				{token ? (
					<span className="flex shrink-0 items-center gap-1.5 font-normal text-text-secondary">
						<StatusDot tone={token.tone} pulse={token.transient} />
						{token.label}
					</span>
				) : null}
			</Label>
			{info ? <RunDetails run={info.run} none="Not running here" /> : <InfoLoading />}
		</>
	);
}
