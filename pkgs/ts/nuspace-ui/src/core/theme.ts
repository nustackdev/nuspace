// Theme ownership for the shell.
//
// The kit ships both themes (its palette.md maps every semantic role twice) and
// flips on a single `.dark` class on <html>.
//
// This module is the one place the class is written. It applies the stored
// preference at import time -- before React mounts, so there is no flash --
// and notifies subscribers on every change.
//
// Not part of the nustd.ui bridge. Purely browser-side.

import { readStored, writeStored } from "@nustackdev/ui-kit";
import { useSyncExternalStore } from "react";

export type Theme = "dark" | "light";

const KEY = "nuspace.theme";
const DEFAULT: Theme = "dark";

const subscribers = new Set<() => void>();

function stored(): Theme | null {
	const v = readStored(KEY);
	return v === "dark" || v === "light" ? v : null;
}

let current: Theme = stored() ?? DEFAULT;

function paint(theme: Theme): void {
	document.documentElement.classList.toggle("dark", theme === "dark");
	// `color-scheme` is what the browser paints its *own* UI from: scrollbars,
	// the overscroll gutter, form controls, caret. None of that reads our CSS,
	// so without this line the scrollbar stays light in dark mode.
	document.documentElement.style.colorScheme = theme;
}

paint(current);

export function getTheme(): Theme {
	return current;
}

export function setTheme(theme: Theme): void {
	if (theme === current) return;
	current = theme;
	paint(theme);
	writeStored(KEY, theme);
	for (const cb of subscribers) cb();
}

export function toggleTheme(): void {
	setTheme(current === "dark" ? "light" : "dark");
}

function subscribe(cb: () => void): () => void {
	subscribers.add(cb);
	return () => subscribers.delete(cb);
}

export function useTheme(): Theme {
	return useSyncExternalStore(subscribe, getTheme, getTheme);
}
