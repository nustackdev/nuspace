// The sidebar header, the fixed top bar: collapse, the wordmark, and a `+` on
// the right for a new Page at the top.

import { cn, IconButton, Shortcut } from "@nustackdev/ui-kit";
import { PanelLeft, Plus } from "lucide-react";
import { NEW_PAGE_KEYS, openAddPage } from "../core/addPage";
import {
	chromeButton,
	sidebarHeader,
	sidebarHeaderEnd,
	sidebarTooltipHint,
	sidebarWordmark,
	sidebarWordmarkNu,
} from "../design";
import { focusSidebarToggle, SIDEBAR_KEYS, setSidebarCollapsed } from "./collapse";

export function SidebarHeader() {
	return (
		<div className={sidebarHeader}>
			<SidebarToggle
				label="Hide sidebar"
				onClick={() => {
					setSidebarCollapsed(true);
					focusSidebarToggle();
				}}
			/>
			<span className={sidebarWordmark}>
				<span className={sidebarWordmarkNu}>nu</span>space
			</span>
			<IconButton
				variant="ghost"
				size="sm"
				ring="inset"
				aria-label="New page"
				tip={
					<>
						New page
						<Shortcut keys={NEW_PAGE_KEYS} size="sm" className={sidebarTooltipHint} />
					</>
				}
				onClick={() => openAddPage()}
				className={cn(chromeButton, sidebarHeaderEnd)}
			>
				<Plus />
			</IconButton>
		</div>
	);
}

/**
 * The `panel-left` button, in the header and, while the sidebar is
 * folded, on the rail (./SidebarRail.tsx).
 */
export function SidebarToggle({ label, onClick }: { label: string; onClick: () => void }) {
	return (
		<IconButton
			variant="ghost"
			size="sm"
			ring="inset"
			aria-label={label}
			tip={
				<>
					{label}
					<Shortcut keys={SIDEBAR_KEYS} size="sm" className={sidebarTooltipHint} />
				</>
			}
			data-sidebar-toggle=""
			onClick={onClick}
			className={chromeButton}
		>
			<PanelLeft />
		</IconButton>
	);
}
