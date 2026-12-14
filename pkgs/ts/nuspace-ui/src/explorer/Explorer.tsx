// ExplorerRef: the viewer for a plane that does not draw itself. Dumb and
// read-only: the plane's facts, its prog and a card per cell. No run
// status, no editing, and it runs nothing: nav starts no run for an
// explorer slot, so there is nothing here to follow. Mirrors
// `nuspace/web/refs/explorer.py`.
//
// Its data is the device's, on the Slot node (../slot/state.ts): the plane's
// facts (`explorer.info`, ../space/info.ts `PlaneInfo`, its counts kept by
// the kernel), sent on open and again when its prog or classes move, and the
// ids of its cards by change (`explorer.insert`, `.remove`, `.clear`), a
// window of the plane's live cells in order that grows a page at a time
// ("Show more", ShellRef `explorer.page`). The last facts are held while new
// ones are on their way, so the body never blinks back to its skeleton.
//
// A card is a frame like a CellFrame: it shows its id in the slot
// (../cellframe/shown.ts) and reads its own row off the space store (name,
// classes, source), so a change to one cell redraws that one card.
//
// It edits nothing, nor does its slot's header: a plane's name, icon and
// cells are edited where it draws itself. A plane flips to its PlaneRef when
// it is given the `web` class (the viewer rule, ../slot/viewer.ts).

import type { Path } from "@nustackdev/ui-core";
import {
	Badge,
	Button,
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
import { memo, type ReactNode, useMemo, useRef } from "react";
import { useShown } from "../cellframe/shown";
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
import { sendShell } from "../slot/shown";
import { useExplorerCards, useExplorerMore, useSlotExplorer } from "../slot/state";
import { coercePlaneInfo, type PlaneInfo } from "../space/info";
import { useSpaceGone, useSpaceNode } from "../space/store";

/** How tall a source shows before it scrolls inside its block, in px. */
const SOURCE_MAX = 240;

/** What a plane made from no spec is called. */
const NO_SPEC = "None";

export function Explorer({
	shell,
	slot,
	slotPath,
	planeId,
}: {
	/** The ShellRef node: a page more is asked there. */
	shell: Path;
	slot: string;
	/** The Slot node: the explorer's facts and cards land there. */
	slotPath: Path;
	planeId: string;
}) {
	const raw = useSlotExplorer(slotPath);
	const info = useHeldInfo(raw, planeId);
	const cards = useExplorerCards(slotPath);
	const more = useExplorerMore(slotPath);
	return (
		<div data-viewer="explorer">
			<div className={explorerColumn("doc")}>
				<Section title="About">{info ? <Facts info={info} /> : <FactsLoading />}</Section>
				<Section title="Prog">
					{info === null ? (
						<Skeleton shape="text" className="h-16 w-full" />
					) : info.prog ? (
						<Code block language="python" value={info.prog} copyable maxHeight={SOURCE_MAX} />
					) : (
						<EmptyState size="sm">No prog</EmptyState>
					)}
				</Section>
				<Section title="Cells" count={info?.cells}>
					{cards.length ? (
						<ul className={explorerCells}>
							{cards.map((id) => (
								<li key={id}>
									<CellCard shell={shell} slot={slot} plane={planeId} id={id} />
								</li>
							))}
						</ul>
					) : (
						<EmptyState size="sm">No cells in this plane</EmptyState>
					)}
					{more ? (
						<Button
							variant="ghost"
							size="sm"
							onClick={() => sendShell(shell, "explorer.page", { slot })}
						>
							Show more
						</Button>
					) : null}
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

function Facts({ info }: { info: PlaneInfo }) {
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
					{info.cells}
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

/**
 * One cell: its name and classes over its source, read-only. Shown in its
 * slot while it is drawn, its row read off the space store: a skeleton until
 * it lands, nothing once its slot's driver dropped it.
 */
const CellCard = memo(function CellCard({
	shell,
	slot,
	plane,
	id,
}: {
	shell: Path;
	slot: string;
	plane: string;
	id: string;
}) {
	useShown(shell, slot, plane, id);
	const node = useSpaceNode(id);
	const gone = useSpaceGone(slot, id);
	if (gone) return null;
	return (
		<Card size="sm" variant="outline" data-cell={id}>
			<CardHeader>
				<div className={explorerCellHead}>
					{node ? (
						<span className="truncate font-mono text-sm text-text-primary">{node.name}</span>
					) : (
						<Skeleton shape="text" className="h-3 w-32" />
					)}
					{node?.classes.length ? <Classes classes={node.classes} /> : null}
				</div>
			</CardHeader>
			<CardContent className="pb-(--card-pad)">
				{node?.source === undefined ? (
					<Skeleton shape="text" className="h-3 w-full" />
				) : node.source ? (
					<Code block language="python" value={node.source} maxHeight={SOURCE_MAX} />
				) : (
					<span className="text-sm text-text-muted">Empty</span>
				)}
			</CardContent>
		</Card>
	);
});
