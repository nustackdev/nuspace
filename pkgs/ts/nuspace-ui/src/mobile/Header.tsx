// The one header every mobile screen wears: the sidebar, a plane, a desk.
// Same height, same place, same lanes, so moving between screens never moves
// the top of the screen. The left is navigation, the middle says where you
// are, the right acts on it:
//
//   | back | ........ title ........ | actions |
//            ........ subtitle .....
//
//   back      ‹, a step back in the app's own history (./back.ts). Empty
//             when there is nothing of the app to go back to (a fresh load,
//             a deep link), and on screens that leave another way (the
//             sidebar closes with a swipe or ☰, editing with Done)
//   title     18px, one line, truncating, centred on the screen while it
//             fits between the lanes, and pushed off centre rather than cut
//             while they leave it room
//   subtitle  a small muted line under it, eg a desk's pane and n/m
//   actions   at most two: 44px tap targets with 20px glyphs at the right
//             edge, or one text button (Done)
//
// It is out of the screen's scroller, a sibling above it: what scrolls goes
// under it, and it never scrolls away. The top safe area is the screen's own
// padding, so every header starts at the same y.

import { IconButton } from "@nustackdev/ui-kit";
import { ChevronLeft } from "lucide-react";
import type * as React from "react";
import {
	mobileHeader,
	mobileHeaderButton,
	mobileHeaderCenter,
	mobileHeaderEnd,
	mobileHeaderStart,
	mobileHeaderSubtitle,
	mobileHeaderTitle,
} from "../design";
import { goBack, useCanGoBack } from "./back";

export function MobileHeader({
	title,
	subtitle,
	label,
	back = true,
	actions,
}: {
	title: React.ReactNode;
	/** A small line under the title. */
	subtitle?: React.ReactNode;
	/** The title's text when `title` is not plain text, for the heading's name. */
	label?: string;
	/** Whether the screen offers back when there is somewhere to go: false on one that leaves another way. */
	back?: boolean;
	/** The buttons at the right edge, left to right: two at most. */
	actions?: React.ReactNode;
}) {
	const canBack = useCanGoBack();
	return (
		<header className={mobileHeader} data-mobile-header="">
			<div className={mobileHeaderStart}>
				{back && canBack ? (
					<HeaderButton label="Back" data-header-back="" onClick={goBack}>
						<ChevronLeft />
					</HeaderButton>
				) : null}
			</div>
			<div className={mobileHeaderCenter}>
				<h1 className={mobileHeaderTitle} aria-label={label} data-header-title="">
					{title}
				</h1>
				{subtitle ? (
					<p className={mobileHeaderSubtitle} data-header-subtitle="">
						{subtitle}
					</p>
				) : null}
			</div>
			<div className={mobileHeaderEnd}>{actions}</div>
		</header>
	);
}

/** One of the header's actions: a 44px tap target around a 20px glyph. */
export function HeaderButton({
	label,
	onClick,
	disabled,
	children,
	...rest
}: {
	label: string;
	onClick: () => void;
	disabled?: boolean;
	children: React.ReactNode;
} & Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, "onClick" | "children">) {
	return (
		<IconButton
			variant="ghost"
			ring="inset"
			{...rest}
			aria-label={label}
			disabled={disabled}
			onClick={onClick}
			className={mobileHeaderButton}
			data-header-action=""
		>
			{children}
		</IconButton>
	);
}
