// The + menu: the same cell types as desktop's `/` menu, from the same
// source (../phone/model.ts `addCellGroups`), in a kit DropdownMenu, which the kit
// draws as a bottom sheet on the phone. A tap adds that cell at the end of the
// plane and closes it. The slot header's + opens it (../../mobile/addCell.ts).

import {
	DropdownMenu,
	DropdownMenuContent,
	DropdownMenuItem,
	DropdownMenuLabel,
} from "@nustackdev/ui-kit";
import { Fragment } from "react";
import { mobileMenuLabel } from "../../design";
import { NodeIcon } from "../../icon/NodeIcon";
import { closeAddCell, useAddCellOpen } from "../../mobile/addCell";
import type { CellSpec } from "../base/types";
import { addCellGroups } from "../phone/model";

export function AddCellMenu({
	cellSpecs,
	onPick,
}: {
	cellSpecs: CellSpec[];
	/** Add a cell made from this one at the end of the plane. */
	onPick: (spec: CellSpec) => void;
}) {
	const open = useAddCellOpen();
	return (
		<DropdownMenu open={open} onOpenChange={(next) => (next ? null : closeAddCell())}>
			{/* The title shows over the sheet's rows on the phone. */}
			<DropdownMenuContent title="Add cell" data-add-cell-menu="">
				{addCellGroups(cellSpecs).map((group, g) => (
					<Fragment key={group.title ?? `_${g}`}>
						{group.title ? <DropdownMenuLabel>{group.title}</DropdownMenuLabel> : null}
						{group.sections.map((section) => (
							<Fragment key={section.heading ?? `_${section.items[0]?.name}`}>
								{section.heading && section.heading !== group.title ? (
									<DropdownMenuLabel>{section.heading}</DropdownMenuLabel>
								) : null}
								{section.items.map((spec) => (
									<DropdownMenuItem
										key={spec.name || "_empty"}
										data-spec={spec.name}
										onSelect={() => onPick(spec)}
									>
										<NodeIcon icon={spec.icon} spec={spec.name} />
										<span className={mobileMenuLabel}>{spec.label}</span>
									</DropdownMenuItem>
								))}
							</Fragment>
						))}
					</Fragment>
				))}
			</DropdownMenuContent>
		</DropdownMenu>
	);
}
