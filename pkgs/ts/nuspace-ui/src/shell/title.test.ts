// The favicon an emoji makes, and what of a Cell's icon the window takes.

import { describe, expect, it } from "vitest";
import { DEFAULT_TITLE, emojiFavicon, showTitle, titleOf } from "./title";

function svgOf(url: string): string {
	expect(url.startsWith("data:image/svg+xml,")).toBe(true);
	return decodeURIComponent(url.slice("data:image/svg+xml,".length));
}

describe("the title of the window", () => {
	it("takes an emoji icon, keeps the logo for any other or none", () => {
		expect(titleOf("a", "emoji:🚀")).toEqual({ title: "a", emoji: "🚀" });
		expect(titleOf("a", "lucide:folder").emoji).toBeNull();
		expect(titleOf("a", "").emoji).toBeNull();
	});

	it("draws the emoji as one svg text", () => {
		const svg = svgOf(emojiFavicon("👩🏽‍💻"));
		expect(svg).toContain('viewBox="0 0 100 100"');
		expect(svg).toMatch(/<text [^>]*>👩🏽‍💻<\/text>/);
		expect(svgOf(emojiFavicon("<&>"))).toContain(">&#60;&#38;&#62;</text>");
	});

	it("swaps the icon links and puts the logo back", () => {
		document.head.innerHTML =
			'<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png" />' +
			'<link rel="apple-touch-icon" href="/apple-icon.png" />';
		// Painting replaces the links, so each check looks them up again.
		const icon = () => document.head.querySelector<HTMLLinkElement>('link[rel="icon"]');
		const first = icon();
		const apple = document.head.querySelector<HTMLLinkElement>('link[rel="apple-touch-icon"]');

		showTitle({ title: "Notes", emoji: "🚀" });
		expect(document.title).toBe("Notes");
		expect(icon()).not.toBe(first);
		expect(icon()?.getAttribute("href")).toBe(emojiFavicon("🚀"));
		expect(icon()?.type).toBe("image/svg+xml");
		expect(apple?.getAttribute("href")).toBe("/apple-icon.png");

		showTitle(DEFAULT_TITLE);
		expect(document.title).toBe("nuspace");
		expect(icon()?.getAttribute("href")).toBe("/favicon-32.png");
		expect(icon()?.type).toBe("image/png");
		expect(icon()?.getAttribute("sizes")).toBe("32x32");
	});
});
