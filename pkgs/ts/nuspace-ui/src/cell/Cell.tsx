// A Cell shown as it is (`cells/<cell>`, ../core/wire.ts): what it is, what it
// holds, how it ran last and what is in it. All of it is read, and nothing here
// changes the Cell or runs it.

import { type Path, useListProp, useProp, useProps, useStringProp } from "@nustackdev/nu-ui";
import { Badge, Button, Heading, NavLink, Text } from "@softstone/ui";
import { Code } from "@softstone/ui/code";
import { Fragment, type ReactNode } from "react";
import { inWords, useLastRun } from "../core/lastRuns";
import {
	type Branch,
	CELLS,
	type CellProps,
	cellHref,
	cellProp,
	emitCells,
	inProp,
	type ListedCell,
	type Look,
	nameOf,
	register,
	TYPES,
} from "../core/wire";
import {
	cellBody,
	cellChild,
	cellChildIcon,
	cellChildName,
	cellChildren,
	cellFacts,
	cellName,
	cellPart,
	cellTitle,
	cellValue,
	cellWords,
	docColumn,
	docRow,
} from "../design";
import { CellIcon } from "../icon/CellIcon";
import { RunDot } from "./RunDot";
import { RunError } from "./RunError";

function Cell({ path }: { path: Path }) {
	const cell = path[path.length - 1];
	const look = useProps(path) as Look;
	const name = useStringProp(path, "name");
	const spec = useStringProp(path, "spec");
	const version = useStringProp(path, "version");
	const args = useStringProp(path, "args");
	const cls = useListProp<string>(path, "cls");
	const attributes = useListProp<CellProps["attributes"][number]>(path, "attributes");
	const run = useLastRun(cell);

	return (
		<div className={docColumn()}>
			<div className={docRow}>
				<div className={cellBody}>
					<div className={cellTitle}>
						<CellIcon look={look} id={cell} size="lg" />
						<Heading as="h1" size="2xl" className={cellName}>
							{nameOf(cell, name)}
						</Heading>
						<RunDot cell={cell} />
					</div>
					<dl className={cellFacts}>
						<Fact label="Class">
							{cls.length ? (
								<span className={cellWords}>
									{cls.map((word) => (
										<Badge key={word} variant="outline">
											{word}
										</Badge>
									))}
								</span>
							) : (
								<None />
							)}
						</Fact>
						<Fact label="Spec">{spec ? `${spec} ${version}` : <None />}</Fact>
						<Fact label="Last run">{run ? inWords(run) : <None>Never ran</None>}</Fact>
					</dl>
					{run?.state === "failed" ? (
						<RunError title="The last run failed" error={run.error} />
					) : null}
					{attributes.length ? (
						<Part title="Attributes">
							<dl className={cellFacts}>
								{attributes.map(([name, value]) => (
									<Fact key={name} label={name}>
										{value}
									</Fact>
								))}
							</dl>
						</Part>
					) : null}
					{args ? (
						<Part title="Args">
							<Code block language="python" value={args} wrap maxHeight={320} />
						</Part>
					) : null}
					<Children cell={cell} />
				</div>
			</div>
		</div>
	);
}

function None({ children = "None" }: { children?: string }) {
	return <span className="text-text-muted">{children}</span>;
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
	return (
		<Fragment>
			<dt className="min-w-0 truncate text-base text-text-muted">{label}</dt>
			<dd className={cellValue}>
				<Text as="span">{children}</Text>
			</dd>
		</Fragment>
	);
}

function Part({ title, children }: { title: string; children: ReactNode }) {
	return (
		<section aria-label={title} className={cellPart}>
			<Heading as="h2" size="lg">
				{title}
			</Heading>
			{children}
		</section>
	);
}

/** What is directly in it, as far as it is there. The sidebar shows the same branch when it is unfolded. */
function Children({ cell }: { cell: string }) {
	const branch = useProp<Branch | null>(CELLS, inProp(cell), null);
	if (!branch?.cells.length) return null;
	return (
		<Part title="Children">
			<div className={cellChildren}>
				{branch.cells.map((id) => (
					<Child key={id} cell={id} />
				))}
			</div>
			{branch.more ? (
				<div>
					<Button variant="ghost" size="sm" onClick={() => emitCells("cell.more", { cell })}>
						Show more
					</Button>
				</div>
			) : null}
		</Part>
	);
}

function Child({ cell }: { cell: string }) {
	const look = useProp<ListedCell | null>(CELLS, cellProp(cell), null);
	if (!look) return null;
	return (
		<NavLink href={cellHref(cell)} className={cellChild}>
			<CellIcon look={look} id={cell} className={cellChildIcon} />
			<span className={cellChildName}>{look.name}</span>
			<RunDot cell={cell} />
			<Text as="span" size="sm" tone="muted">
				{look.kind}
			</Text>
		</NavLink>
	);
}

register(TYPES.cell, { component: Cell });
