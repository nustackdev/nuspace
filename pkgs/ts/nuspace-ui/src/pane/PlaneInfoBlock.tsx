// A plane's facts, read-only, in two parts, each about one thing:
//
//   plane facts  what the plane is: the spec it was made from, how many
//                cells and planes it holds, when it was edited and made
//   run facts    how it runs in this pane: the state, then the run's rows
//
// The plane menu (../menu/PlaneMenuItems.tsx) puts the first under its head
// and the second in its run group. The phone's plane sheet shows both under
// one head (`PlaneInfoBlock`, ../mobile/plane/PlaneInfoSheet.tsx).
//
// Both read the answer to `plane.info` (../plane/info.ts), asked for as a
// menu opens; until it lands they are skeletons. A pane's node answers with
// both; the sidebar's, for a Planes tree row, with the facts alone. The run is the pane's
// plane run, read the way a cell's status reads its cell run.

import type { Path } from "@nustackdev/ui-core";
import {
	DropdownMenuDetail,
	DropdownMenuDetails,
	DropdownMenuLabel,
	StatusDot,
} from "@nustackdev/ui-kit";
import type * as React from "react";
import { CELL_STATUS } from "../design";
import { NodeIcon } from "../icon/NodeIcon";
import { At, InfoHead, InfoLoading, RunDetails } from "../plane/InfoParts";
import { runState } from "../plane/info";
import { usePlaneInfo } from "./state";

/** What a plane made from no spec is called. */
const PLANE = "Plane";

type LabelPart = React.ComponentType<{ className?: string; children?: React.ReactNode }>;

/** What the plane is: its spec, its cells and planes, when it was edited and made. */
export function PlaneFacts({
	path,
	planeId,
	spec = true,
}: {
	/** The node the `plane.info` answer lands on: a pane's, or the sidebar's. */
	path: Path;
	/** The plane it is about: an answer about another (a late one) reads as loading. */
	planeId?: string;
	/** The spec row; left off where a head names it already. */
	spec?: boolean;
}) {
	const info = usePlaneInfo(path);
	if (!info || (planeId !== undefined && info.planeId !== planeId)) return <InfoLoading />;
	return (
		<DropdownMenuDetails>
			{spec ? <DropdownMenuDetail label="Spec">{info.label || PLANE}</DropdownMenuDetail> : null}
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

/** How the plane runs in this pane: "Run" with its state, then the run's rows. */
export function RunFacts({
	panePath,
	Label = DropdownMenuLabel,
}: {
	panePath: Path;
	/** The menu's label part, a dropdown's unless given. */
	Label?: LabelPart;
}) {
	const info = usePlaneInfo(panePath);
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
			{info ? <RunDetails run={info.run} none="Not running in this pane" /> : <InfoLoading />}
		</>
	);
}

/** Both under one head, the plane's icon and spec with the run's state: the phone's sheet. */
export function PlaneInfoBlock({
	panePath,
	planeId,
	icon,
}: {
	panePath: Path;
	planeId: string;
	icon: string;
}) {
	const info = usePlaneInfo(panePath);
	return (
		<>
			<InfoHead
				icon={<NodeIcon icon={icon} id={planeId} />}
				title={info ? info.label || PLANE : null}
				state={info ? runState(info.run) : null}
			/>
			{info ? (
				<>
					<PlaneFacts path={panePath} spec={false} />
					<DropdownMenuLabel>Run</DropdownMenuLabel>
					<RunDetails run={info.run} none="Not running in this pane" />
				</>
			) : (
				<InfoLoading />
			)}
		</>
	);
}
