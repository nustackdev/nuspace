// The title and the favicon of the window: the name of the Cell on the stage,
// with that of the desk after it when it is on one, and its icon when that is
// an emoji. A lucide icon, or none, keeps the nu
// logo. With none, or an address that leads nowhere, the defaults
// index.html ships. One still on its way changes nothing, so a move goes
// from one Cell straight to the next.
//
// The emoji is an SVG data URL written onto fresh copies of the icon links
// index.html declares, and each link keeps its original href on a data
// attribute, so going back to the logo is a copy, not a guess.

import { parseIcon } from "@nustackdev/ui-kit";
import { useEffect } from "react";
import { useDesks } from "../core/desks";
import { useListening } from "../core/openList";
import { usePlace } from "../core/place";
import { useFocusedCell, useRoute } from "../core/router";
import { deskLabel } from "../desk/model";

export type Title = {
	title: string;
	/** The favicon's emoji, null for the nu logo. */
	emoji: string | null;
};

export const DEFAULT_TITLE: Title = { title: "nuspace", emoji: null };

/** What the window shows for a Cell, on the desk of that name, "" for none. */
export function titleOf(name: string, icon: string, desk = ""): Title {
	// Only an emoji paints the favicon: a glyph or a gricon keeps the logo.
	const parsed = parseIcon(icon);
	return {
		title: desk ? `${name} · ${desk}` : name,
		emoji: parsed?.kind === "emoji" ? parsed.char : null,
	};
}

function escapeXml(text: string): string {
	return text.replace(/[<>&"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** An emoji as a favicon: one <text> filling a square SVG, as a data URL. */
export function emojiFavicon(char: string): string {
	const svg =
		'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">' +
		'<text x="50" y="50" font-size="88" text-anchor="middle" dominant-baseline="central">' +
		`${escapeXml(char)}</text></svg>`;
	return `data:image/svg+xml,${encodeURIComponent(svg)}`;
}

// -- The DOM -----------------------------------------------------------------

let shown = DEFAULT_TITLE;

function iconLinks(): HTMLLinkElement[] {
	return Array.from(document.head.querySelectorAll<HTMLLinkElement>('link[rel="icon"]'));
}

/**
 * Point every icon link at the emoji, or back at the logo when null.
 *
 * Each link is replaced, not edited: Chrome does not always repaint the tab
 * when a live link's href changes, most of all on the way back to the logo
 * it already has cached.
 */
function paintFavicon(emoji: string | null): void {
	const href = emoji ? emojiFavicon(emoji) : null;
	for (const old of iconLinks()) {
		const link = old.cloneNode() as HTMLLinkElement;
		if (link.dataset.logo === undefined) {
			link.dataset.logo = link.getAttribute("href") ?? "";
			link.dataset.logoType = link.type;
			link.dataset.logoSizes = link.getAttribute("sizes") ?? "";
		}
		if (href) {
			link.type = "image/svg+xml";
			link.setAttribute("sizes", "any");
			link.href = href;
		} else {
			link.type = link.dataset.logoType ?? "";
			if (link.dataset.logoSizes) link.setAttribute("sizes", link.dataset.logoSizes);
			else link.removeAttribute("sizes");
			link.setAttribute("href", link.dataset.logo);
		}
		old.replaceWith(link);
	}
}

/** Show `next`. A no-op for whatever part of it is already showing. */
export function showTitle(next: Title): void {
	if (next.title !== shown.title) document.title = next.title;
	if (next.emoji !== shown.emoji) paintFavicon(next.emoji);
	shown = next;
}

// -- The hook ----------------------------------------------------------------

/** Keep the title in step with the stage. Used once, by the shell. */
export function useTitle(): void {
	const listening = useListening();
	const route = useRoute();
	const desk = useDesks()?.[route.kind === "item" || route.kind === "desk" ? route.desk : ""];
	const on = desk ? deskLabel(desk.name) : "";
	const { name, icon, missing } = usePlace(useFocusedCell());
	const none = route.kind === "missing" || route.kind === "desk" || missing;
	useEffect(() => {
		if (!listening) return;
		if (none) showTitle(on ? { title: on, emoji: null } : DEFAULT_TITLE);
		else if (name) showTitle(titleOf(name, icon, on));
	}, [listening, none, name, icon, on]);
}
