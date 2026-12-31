// The section: a title line over rows, or with no title just the rows. The
// title folds and unfolds them, the chevron after it saying which, and has its
// actions at its right end.
//
// The fold is controlled, because the body's one tab stop (./focus.ts) has to
// know which rows are drawn: `useSectionFold` keeps it across reloads, for this
// browser.

import { cn, IconButton, InlineEdit } from "@softstone/ui";
import { ChevronRight } from "lucide-react";
import type * as React from "react";
import { useCallback, useState } from "react";
import { readStored, writeStored } from "../core/stored";
import {
	sidebarInput,
	sidebarRows,
	sidebarSection,
	sidebarSectionAction,
	sidebarSectionActions,
	sidebarSectionChevron,
	sidebarSectionHead,
	sidebarSectionLabel,
	sidebarSectionTitle,
	sidebarSectionTitleButton,
} from "../design";

export function SidebarSection({
	label,
	title,
	children,
}: {
	/** Its accessible name. */
	label: string;
	title?: {
		folded: boolean;
		onFoldedChange: (folded: boolean) => void;
		/** Buttons on the right end, shown while the line is hovered. */
		actions?: React.ReactNode;
		/** What makes the line one that is dragged and dropped on, and its look then. */
		line?: React.HTMLAttributes<HTMLDivElement>;
		/** Drawn over the line: where a drop lands. */
		mark?: React.ReactNode;
		/** A field in place of the name while it is given. */
		rename?: { onCommit: (name: string) => void; onCancel: () => void } | null;
	};
	children: React.ReactNode;
}) {
	return (
		<section aria-label={label} className={sidebarSection}>
			{title ? (
				<div {...title.line} className={cn(sidebarSectionHead, title.line?.className)}>
					{title.rename ? (
						<span className={sidebarSectionTitle}>
							<InlineEdit
								initial={label}
								label={`Rename ${label}`}
								className={sidebarInput}
								{...title.rename}
							/>
						</span>
					) : (
						<button
							type="button"
							aria-expanded={!title.folded}
							onClick={() => title.onFoldedChange(!title.folded)}
							className={cn(sidebarSectionTitle, sidebarSectionTitleButton)}
						>
							<span data-drag-title className={sidebarSectionLabel}>
								{label}
							</span>
							<ChevronRight aria-hidden="true" className={sidebarSectionChevron(!title.folded)} />
						</button>
					)}
					<div data-row-action="" className={sidebarSectionActions}>
						{title.actions}
					</div>
					{title.mark}
				</div>
			) : null}
			{title?.folded ? null : (
				<div role="tree" aria-label={label} className={sidebarRows}>
					{children}
				</div>
			)}
		</section>
	);
}

/** A section's fold, kept across reloads. */
export function useSectionFold(id: string): [boolean, (folded: boolean) => void] {
	const key = `nuspace.sidebar.${id}.folded`;
	const [folded, setFolded] = useState(() => readStored(key) === "1");
	const set = useCallback(
		(next: boolean) => {
			setFolded(next);
			writeStored(key, next ? "1" : "0");
		},
		[key],
	);
	return [folded, set];
}

/** A section title's action: the section buttons' look, with its tooltip. */
export function SectionAction({
	label,
	tip = label,
	onClick,
	children,
}: {
	label: string;
	/** What it says while hovered, when that is less than the label. */
	tip?: string;
	onClick: () => void;
	children: React.ReactNode;
}) {
	return (
		<IconButton
			variant="ghost"
			size="xs"
			ring="inset"
			aria-label={label}
			tip={tip}
			onClick={onClick}
			className={sidebarSectionAction}
		>
			{children}
		</IconButton>
	);
}
