// The inspector: the viewer for a plane without UI. Dumb and read-only: the
// plane's info, its prog and a card per cell by name. No run status, no
// editing, no run or stop, and it runs nothing: the server starts no run for
// its pane (only web-viewer panes own one), so its plane's prog drives no
// cell here and none loads. Each card is a bare row: the cell's name, and
// its classes and source only if it were loaded.
//
// Its data rides the pane's node like any pane's: the head (title and icon,
// which the pane's header shows, not this), `set_order` (each cell's name)
// and `set_plane_info`, which the server ships on open and when the plane's
// node or entries change (../plane/info.ts), its cell count among it. The
// last one landed for this plane is held, so the body never blinks back to
// its skeleton.
//
// It edits nothing, nor does its pane's header: a plane's name, icon and
// cells are edited where the web viewer draws it. A plane flips to the web
// viewer when it is given the `web` class (`viewer` in the head).

import type { Path } from "@nustackdev/ui-core";
import {
	Badge,
	Card,
	CardContent,
	CardHeader,
	Code,
	EmptyState,
	Heading,
	Skeleton,
	Table,
	TableBody,
	TableCell,
	TableRow,
} from "@nustackdev/ui-kit";
import { type ReactNode, useRef } from "react";
import {
	inspectorCellHead,
	inspectorCells,
	inspectorClasses,
	inspectorColumn,
	inspectorHeading,
	inspectorSection,
	inspectorSectionBody,
} from "../design";
import { usePlaneInfo } from "../pane/state";
import { At } from "../plane/InfoParts";
import type { PlaneInfo } from "../plane/info";
import type { ActivePlane, Cell } from "../plane/types";

/** How tall a source shows before it scrolls inside its block, in px. */
const SOURCE_MAX = 240;

/** What a plane made from no spec is called. */
const NO_SPEC = "None";

export function Inspector({
	panePath,
	plane,
}: {
	/** The pane's node: its info lands there. */
	panePath: Path;
	plane: ActivePlane;
}) {
	const info = useHeldInfo(panePath, plane.plane_id);
	return (
		<div data-viewer="inspector">
			<div className={inspectorColumn(plane.meta.width)}>
				<Section title="About">
					{info ? <Facts info={info} cells={plane.cells.length} /> : <FactsLoading />}
				</Section>
				<Section title="Prog">
					{info === null ? (
						<Skeleton shape="text" className="h-16 w-full" />
					) : info.prog ? (
						<Code block language="python" value={info.prog} copyable maxHeight={SOURCE_MAX} />
					) : (
						<EmptyState size="sm">No prog</EmptyState>
					)}
				</Section>
				<Section title="Cells" count={plane.cells.length}>
					{plane.cells.length ? (
						<ul className={inspectorCells}>
							{plane.cells.map((c) => (
								<li key={c.id}>
									<CellCard cell={c} />
								</li>
							))}
						</ul>
					) : (
						<EmptyState size="sm">No cells in this plane</EmptyState>
					)}
				</Section>
			</div>
		</div>
	);
}

/** The pane's plane info, the last one landed for `planeId` held, so the body keeps it until the next replaces it. */
function useHeldInfo(panePath: Path, planeId: string): PlaneInfo | null {
	const info = usePlaneInfo(panePath);
	const held = useRef<PlaneInfo | null>(null);
	if (info && info.planeId === planeId) held.current = info;
	else if (held.current && held.current.planeId !== planeId) held.current = null;
	return held.current;
}

function Section({
	title,
	count,
	children,
}: {
	title: string;
	count?: number;
	children: ReactNode;
}) {
	return (
		<section className={inspectorSection} aria-label={title}>
			<div className={inspectorSectionBody}>
				<div className={inspectorHeading}>
					<Heading as="h2" size="lg">
						{title}
					</Heading>
					{count !== undefined ? (
						<span className="font-mono text-xs text-text-muted">{count}</span>
					) : null}
				</div>
				{children}
			</div>
		</section>
	);
}

function Classes({ classes }: { classes: string[] }) {
	return (
		<span className={inspectorClasses}>
			{classes.map((c) => (
				<Badge key={c} variant="outline" size="sm">
					{c}
				</Badge>
			))}
		</span>
	);
}

function Facts({ info, cells }: { info: PlaneInfo; cells: number }) {
	return (
		<Table density="compact">
			<TableBody>
				<Fact label="Spec">
					{info.spec ? (
						<>
							{info.label ? `${info.label} ` : null}
							<span className="font-mono text-text-muted">{info.spec}</span>
						</>
					) : (
						NO_SPEC
					)}
				</Fact>
				<Fact label="Classes">
					{info.classes.length ? <Classes classes={info.classes} /> : "None"}
				</Fact>
				<Fact label="Cells" mono>
					{cells}
				</Fact>
				<Fact label="Planes" mono>
					{info.children}
				</Fact>
				<Fact label="Edited">
					<At ts={info.modifiedAt} />
				</Fact>
				<Fact label="Created">
					<At ts={info.createdAt} />
				</Fact>
			</TableBody>
		</Table>
	);
}

function Fact({ label, mono, children }: { label: string; mono?: boolean; children: ReactNode }) {
	return (
		<TableRow>
			<TableCell className="text-text-muted">{label}</TableCell>
			<TableCell className={mono ? "font-mono" : undefined}>{children}</TableCell>
		</TableRow>
	);
}

function FactsLoading() {
	return (
		<div className="flex flex-col gap-2" aria-busy="true">
			<Skeleton shape="text" className="h-3 w-40" />
			<Skeleton shape="text" className="h-3 w-32" />
			<Skeleton shape="text" className="h-3 w-36" />
		</div>
	);
}

/** One cell: its name, and when loaded its classes over its source, read-only. */
function CellCard({ cell }: { cell: Cell }) {
	if (!cell.loaded) {
		return (
			<Card size="sm" variant="outline" data-cell={cell.id}>
				<CardHeader className="pb-(--card-pad)">
					<span className="truncate font-mono text-sm text-text-primary">{cell.name}</span>
				</CardHeader>
			</Card>
		);
	}
	return (
		<Card size="sm" variant="outline" data-cell={cell.id}>
			<CardHeader>
				<div className={inspectorCellHead}>
					<span className="truncate font-mono text-sm text-text-primary">{cell.name}</span>
					{cell.classes.length ? <Classes classes={cell.classes} /> : null}
				</div>
			</CardHeader>
			<CardContent className="pb-(--card-pad)">
				{cell.source ? (
					<Code block language="python" value={cell.source} maxHeight={SOURCE_MAX} />
				) : (
					<span className="text-sm text-text-muted">Empty</span>
				)}
			</CardContent>
		</Card>
	);
}
