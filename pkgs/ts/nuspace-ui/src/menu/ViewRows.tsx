// A plane menu's view group: how the plane shows on the web, one row per
// entry in ../plane/settings.ts. These are the plane's own flags, kept with
// the plane server side. Every pane place shows them; a Planes tree row does
// not (./PlaneMenuItems.tsx `PLACE_ROWS`).
//
// A switch is a label and a switch, the whole row the item, so the arrows
// reach it and Enter, Space or a click anywhere on it flips the switch, and
// the menu stays open for the next one. The switch only shows the state; the
// row carries it for a screen reader. A choice is its label over a row of
// tiles, one item per value, each a small picture of what it does over its
// name.

import { Switch } from "@nustackdev/ui-kit";
import type { ReactNode } from "react";
import {
	type PlaneWidth,
	paneMenuChoice,
	paneMenuChoiceItem,
	paneMenuChoices,
	paneMenuHint,
	paneMenuLabel,
	paneMenuRow,
	paneMenuSwitch,
	paneMenuText,
	paneMenuWidthPicture,
} from "../design";
import { PLANE_SETTINGS, type PlaneSetting } from "../plane/settings";
import type { MenuParts } from "./parts";

/** The plane's view flags as they stand, and how the place sets them. */
export type PlaneView = {
	values: Readonly<Record<string, unknown>>;
	onChange: (patch: Record<string, boolean | string>) => void;
};

/** The view group's rows, in ../plane/settings.ts order. */
export function viewRows(parts: MenuParts, view: PlaneView): ReactNode[] {
	return PLANE_SETTINGS.map((s) => (
		<SettingRow key={s.key} parts={parts} setting={s} view={view} />
	));
}

function SettingRow({
	parts,
	setting,
	view,
}: {
	parts: MenuParts;
	setting: PlaneSetting;
	view: PlaneView;
}) {
	const { Item } = parts;
	const { values, onChange } = view;
	if (setting.kind === "choice") {
		return (
			<div className={paneMenuChoice}>
				<span className={paneMenuLabel}>{setting.label}</span>
				<div className={paneMenuChoices}>
					{setting.options.map((o) => {
						const on = values[setting.key] === o.value;
						return (
							<Item
								key={o.value}
								role="menuitemradio"
								aria-checked={on}
								className={paneMenuChoiceItem(on)}
								onSelect={(e) => {
									e.preventDefault();
									if (!on) onChange({ [setting.key]: o.value });
								}}
							>
								<WidthPicture width={o.value} />
								<span title={o.hint}>{o.label}</span>
							</Item>
						);
					})}
				</div>
			</div>
		);
	}
	const on = values[setting.key] === true;
	return (
		<Item
			role="menuitemcheckbox"
			aria-checked={on}
			className={paneMenuRow}
			onSelect={(e) => {
				e.preventDefault();
				onChange({ [setting.key]: !on });
			}}
		>
			<span className={paneMenuText}>
				<span className={paneMenuLabel}>{setting.label}</span>
				<span className={paneMenuHint}>{setting.hint}</span>
			</span>
			<Switch size="sm" checked={on} tabIndex={-1} aria-hidden className={paneMenuSwitch} />
		</Item>
	);
}

/** Where the content's lines start and how long they run, in a 32 wide pane. */
const WIDTH_LINES: Record<PlaneWidth, [number, number]> = {
	doc: [11, 10],
	board: [7, 18],
	full: [3, 26],
};

/**
 * A width as a picture: a pane's outline and three lines of content as wide
 * as the setting lets them run. Sized inline, so the menu item's own icon
 * size never squares it.
 */
function WidthPicture({ width }: { width: PlaneWidth }) {
	const [x, w] = WIDTH_LINES[width];
	return (
		<svg
			viewBox="0 0 32 20"
			aria-hidden
			className={paneMenuWidthPicture}
			style={{ width: 32, height: 20 }}
		>
			<rect
				x={0.5}
				y={0.5}
				width={31}
				height={19}
				rx={2.5}
				fill="none"
				stroke="currentColor"
				strokeOpacity={0.45}
			/>
			<rect x={x} y={5} width={w} height={2} rx={1} fill="currentColor" />
			<rect x={x} y={9} width={w} height={2} rx={1} fill="currentColor" />
			<rect x={x} y={13} width={w * 0.6} height={2} rx={1} fill="currentColor" />
		</svg>
	);
}
