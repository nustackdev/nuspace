// The dock: the phone's places, the kit BottomBar across the bottom under
// the thumb, on every screen. Four icons, no labels, the same static entries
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
// Which places, and which one is current, are nuspace's (./model.ts
// `activeTab`): ☰ while the sidebar is open, a role's while its plane shows.
// The bar and its items are the kit's. Plain navigation, not tabs with
// stacks of their own: every tap is one move on the one history, and back
// walks it as it does everywhere else.
//
// While cells are edited (../plane/editing.ts) it hides: the header says so
// and holds Done, and the screen takes the room.

import { BottomBar, BottomBarItem } from "@nustackdev/ui-kit/touch";
import { Menu } from "lucide-react";
import { useRoles } from "../../core/desks";
import { useRoute } from "../../core/router";
import { mobileDock } from "../../design";
import { NAV_ITEMS, openRole } from "../../sidebar/nav";
import { useEditing } from "../plane/editing";
import { leaveThen, toggleSidebar, useSidebarOpen } from "../sidebar/open";
import { activeTab } from "./model";

export function Dock() {
	const sidebar = useSidebarOpen();
	const editing = useEditing();
	const route = useRoute();
	const roles = useRoles();

	const lit = activeTab(route, roles, sidebar);
	return (
		<BottomBar label="Controls" hidden={!!editing} className={mobileDock} data-dock="">
			<BottomBarItem
				label="Planes"
				icon={<Menu />}
				active={lit === "sidebar"}
				aria-expanded={sidebar}
				data-dock-tab="sidebar"
				onClick={toggleSidebar}
			/>
			{NAV_ITEMS.map(({ role, label, icon: Icon }) => (
				<BottomBarItem
					key={role}
					label={label}
					icon={<Icon />}
					active={lit === role}
					data-dock-tab={role}
					onClick={() => leaveThen(() => openRole(role))}
				/>
			))}
		</BottomBar>
	);
}
