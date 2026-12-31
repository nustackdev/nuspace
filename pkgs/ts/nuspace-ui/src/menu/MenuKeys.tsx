import { Shortcut } from "@softstone/ui";
import type { ReactNode } from "react";
import { menuFoot, menuKey } from "../design";

/** One hint: the keys, and what they do. */
export function MenuKey({ keys, children }: { keys: string[]; children: ReactNode }) {
	return (
		<span className={menuKey}>
			{keys.map((key) => (
				<Shortcut key={key} keys={key.split("+")} size="sm" />
			))}
			{children}
		</span>
	);
}

/** The keys along the bottom of a menu: move, `action` on Enter, close. `more` is what only this one has. */
export function MenuKeys({
	action,
	group = false,
	more,
}: {
	action: string;
	/** Whether Tab goes to the next group. */
	group?: boolean;
	more?: ReactNode;
}) {
	return (
		<div className={menuFoot}>
			<MenuKey keys={["up", "down"]}>Navigate</MenuKey>
			{group ? <MenuKey keys={["tab"]}>Next group</MenuKey> : null}
			<MenuKey keys={["enter"]}>{action}</MenuKey>
			<MenuKey keys={["esc"]}>Close</MenuKey>
			{more ? <span className="ml-auto">{more}</span> : null}
		</div>
	);
}
