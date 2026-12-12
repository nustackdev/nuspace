// ExplorerRef: the viewer for a plane that does not draw itself. Dumb and
// read-only: the plane's facts, its prog and a card per cell. No run
// status, no editing, and it runs nothing: nav starts no run for an
// explorer slot, so there is nothing here to follow. Mirrors
// `nuspace/web/refs/explorer.py`.
//
// Its data is the device's, on the Slot node (`set_explorer {info}`,
// ../slot/state.ts): the plane's facts (../space/info.ts `PlaneInfo`) and its
// cells (`cells: [{id, name, classes, source}]`), sent on open and again
// when the plane's prog, classes or entries change. The last facts are held
// while new ones are on their way, so the body never blinks back to its
// skeleton.
//
// It edits nothing, nor does its slot's header: a plane's name, icon and
// cells are edited where it draws itself. A plane flips to its PlaneRef when
// it is given the `web` class (the viewer rule, ../slot/viewer.ts).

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
import { type ReactNode, useMemo, useRef } from "react";
import {
	explorerCellHead,
	explorerCells,
	explorerClasses,
	explorerColumn,
	explorerHeading,
	explorerSection,
	explorerSectionBody,
} from "../design";
import { At } from "../menu/InfoParts";
import { coerceExplorerCells, type ExplorerCell, useSlotExplorer } from "../slot/state";
import { coercePlaneInfo, type PlaneInfo } from "../space/info";

/** How tall a source shows before it scrolls inside its block, in px. */
const SOURCE_MAX = 240;

/** What a plane made from no spec is called. */
const NO_SPEC = "None";

export function Explorer({
	slotPath,
	planeId,
}: {
	/** The Slot node: the explorer's facts land there. */
	slotPath: Path;
	planeId: string;
}) {
	const raw = useSlotExplorer(slotPath);
	const info = useHeldInfo(raw, planeId);
	const cells = useMemo(
		() => coerceExplorerCells((raw as { cells?: unknown } | null)?.cells),
		[raw],
	);
	return (
		<div data-viewer="explorer">
			<div className={explorerColumn("doc")}>
				<Section title="About">
					{info ? <Facts info={info} cells={cells.length} /> : <FactsLoading />}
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
				<Section title="Cells" count={cells.length}>
					{cells.length ? (
						<ul className={explorerCells}>
							{cells.map((c) => (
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

/**
 * The slot's explorer facts, the last one landed for `planeId` held while
 * the next is on its way (a null between), so the body keeps it until the
 * answer replaces it.
 */
function useHeldInfo(raw: unknown, planeId: string): PlaneInfo | null {
	const info = useMemo(() => coercePlaneInfo(raw), [raw]);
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
		<section className={explorerSection} aria-label={title}>
			<div className={explorerSectionBody}>
				<div className={explorerHeading}>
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
		<span className={explorerClasses}>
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

/** One cell: its name and classes over its source, read-only. */
function CellCard({ cell }: { cell: ExplorerCell }) {
	return (
		<Card size="sm" variant="outline" data-cell={cell.id}>
			<CardHeader>
				<div className={explorerCellHead}>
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
