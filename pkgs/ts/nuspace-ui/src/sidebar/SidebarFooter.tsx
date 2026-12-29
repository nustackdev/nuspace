// The sidebar footer, the fixed bottom bar: where nuspace lives on the web and
// the keyboard shortcuts on the left, the window's own state on the right.
//
// The connection dot and the theme flip belong to the window and not to the
// space: the server writes no node for either. They live down here because the
// sidebar is the only edge the shell has.

import {
	IconButton,
	Shortcut,
	StatusDot,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@nustackdev/ui-kit";
import type { LucideIcon } from "lucide-react";
import { BookOpen, Github, Keyboard, Moon, Sun } from "lucide-react";
import { type Status, useConnectionStatus } from "../core/connection";
import { KEYS_KEYS, setKeysOpen } from "../core/keys";
import { toggleTheme, useTheme } from "../core/theme";
import {
	chromeButton,
	sidebarFooter,
	sidebarFooterSpace,
	sidebarStatus,
	sidebarTooltipHint,
} from "../design";

const GITHUB_URL = "https://github.com/nustackdev/nuspace";
const DOCS_URL = "https://nustack.dev/docs";

/** The status of the socket -> the kit's status tones. */
const CONNECTION_TONE: Record<Status, "ok" | "info" | "warn" | "danger"> = {
	connected: "ok",
	connecting: "info",
	reconnecting: "warn",
	disconnected: "danger",
};

/** The status of the socket -> the words the tooltip shows. */
const CONNECTION_LABEL: Record<Status, string> = {
	connected: "Connected",
	connecting: "Connecting",
	reconnecting: "Reconnecting",
	disconnected: "Disconnected",
};

/** A link out, as a chrome button. Opens in a new tab. */
function FooterLink({
	href,
	label,
	hint,
	icon: Icon,
}: {
	href: string;
	label: string;
	/** The tooltip, when it says more than the label. */
	hint?: string;
	icon: LucideIcon;
}) {
	return (
		<IconButton
			variant="ghost"
			size="sm"
			ring="inset"
			aria-label={label}
			tip={hint ?? label}
			tipSide="top"
			className={chromeButton}
			asChild
		>
			<a href={href} target="_blank" rel="noreferrer">
				<Icon />
			</a>
		</IconButton>
	);
}

/** What the socket is doing, as a dot. The words are in the tooltip. */
function ConnectionDot() {
	const status = useConnectionStatus();
	const tone = CONNECTION_TONE[status];
	const label = CONNECTION_LABEL[status];
	const busy = status === "connecting" || status === "reconnecting";
	return (
		<Tooltip>
			<TooltipTrigger asChild>
				{/* biome-ignore lint/a11y/noNoninteractiveTabindex: a keyboard has to reach the tooltip */}
				<span role="status" aria-label={label} tabIndex={0} className={sidebarStatus}>
					<StatusDot tone={tone} pulse={busy} />
				</span>
			</TooltipTrigger>
			<TooltipContent side="top">{label}</TooltipContent>
		</Tooltip>
	);
}

/** Opens the keyboard shortcuts sheet (../shell/KeysDialog.tsx). */
function KeysButton() {
	return (
		<IconButton
			variant="ghost"
			size="sm"
			ring="inset"
			aria-label="Keyboard shortcuts"
			aria-keyshortcuts="Meta+/ Control+/"
			tip={
				<>
					Keyboard shortcuts
					<Shortcut keys={KEYS_KEYS} size="sm" className={sidebarTooltipHint} />
				</>
			}
			tipSide="top"
			onClick={() => setKeysOpen(true)}
			className={chromeButton}
		>
			<Keyboard />
		</IconButton>
	);
}

function ThemeToggle() {
	const theme = useTheme();
	const next = theme === "dark" ? "light" : "dark";
	const Icon = theme === "dark" ? Sun : Moon;
	return (
		<IconButton
			variant="ghost"
			size="sm"
			ring="inset"
			aria-label={`Switch to ${next} theme`}
			tip={`${next === "dark" ? "Dark" : "Light"} theme`}
			tipSide="top"
			onClick={toggleTheme}
			className={chromeButton}
		>
			<Icon />
		</IconButton>
	);
}

export function SidebarFooter() {
	return (
		<div className={sidebarFooter}>
			<FooterLink href={GITHUB_URL} label="GitHub" icon={Github} />
			<FooterLink href={DOCS_URL} label="Docs" icon={BookOpen} />
			<KeysButton />
			<div className={sidebarFooterSpace} />
			<ConnectionDot />
			<ThemeToggle />
		</div>
	);
}
