// The dock: the phone's control pane, one bar across the bottom under the
// thumb, on every screen. Four icons, no labels, the same static entries
// desktop's sidebar keeps above its tree:
//
//   | ☰ | ⌂ | ⌕ | ⚙ |
//
//   ☰   the sidebar screen (../sidebar/open.ts): opens it, and closes it
//       again while it is open
//   ⌂ ⌕ ⚙  home, search and settings: their planes (../../sidebar/nav.ts),
//       found through the roles. From the sidebar screen the sidebar closes
//       first and the plane opens after (`leaveThen`), as its rows do
//
// The button for what is on screen is lit (./model.ts `activeTab`): ☰ while
// the sidebar is open, a role's while its plane shows. Plain navigation, not
// tabs with stacks of their own: every tap is one move on the one history,
// and back walks it as it does everywhere else.
//
// It sits in the frame's flow under the screen, so whatever scrolls above it
// ends at its top edge, and over the sidebar screen, which stops at the same
// edge. While cells are edited (../plane/editing.ts) it gives way to the
// edit bar.

import { Button, IconButton } from "@nustackdev/ui-kit";
import { Menu } from "lucide-react";
import type * as React from "react";
import { useRoles } from "../../core/desks";
import { useRoute } from "../../core/router";
import {
	mobileDock,
	mobileDockBar,
	mobileDockButton,
	mobileDockDone,
	mobileDockHint,
} from "../../design";
import { NAV_ITEMS, openRole } from "../../sidebar/nav";
import { doneEditing, useEditing } from "../plane/editing";
import { leaveThen, toggleSidebar, useSidebarOpen } from "../sidebar/open";
import { activeTab, type Tab } from "./model";

export function Dock() {
	const sidebar = useSidebarOpen();
	const editing = useEditing();
	const route = useRoute();
	const roles = useRoles();

	if (editing) return <EditBar />;
	const lit = activeTab(route, roles, sidebar);
	return (
		<nav aria-label="Controls" className={mobileDock} data-dock="">
			<DockButton
				tab="sidebar"
				label="Planes"
				lit={lit}
				aria-expanded={sidebar}
				onClick={toggleSidebar}
			>
				<Menu />
			</DockButton>
			{NAV_ITEMS.map(({ role, label, icon: Icon }) => (
				<DockButton
					key={role}
					tab={role}
					label={label}
					lit={lit}
					onClick={() => leaveThen(() => openRole(role))}
				>
					<Icon />
				</DockButton>
			))}
		</nav>
	);
}

/** One of the dock's icons: a tap target its share of the bar wide, lit for what is on screen. */
function DockButton({
	tab,
	label,
	lit,
	onClick,
	children,
	...rest
}: {
	tab: Tab;
	label: string;
	lit: Tab | null;
	onClick: () => void;
	children: React.ReactNode;
} & Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, "onClick" | "children">) {
	const on = lit === tab;
	return (
		<IconButton
			variant="ghost"
			ring="inset"
			{...rest}
			aria-label={label}
			aria-current={on && tab !== "sidebar" ? "page" : undefined}
			data-dock-tab={tab}
			data-active={on ? "" : undefined}
			onClick={onClick}
			className={mobileDockButton(on)}
		>
			{children}
		</IconButton>
	);
}

/** The bar while editing cells: the hint on the left, Done under the thumb on the right. */
function EditBar() {
	return (
		<div role="toolbar" aria-label="Editing cells" className={mobileDockBar} data-dock="editing">
			<span className={mobileDockHint}>Tap a cell for its options</span>
			<Button size="lg" className={mobileDockDone} onClick={doneEditing} data-dock-done="">
				Done
			</Button>
		</div>
	);
}
