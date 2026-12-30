// What this browser keeps between visits: a string by key, in localStorage.

/**
 * Read `key` from localStorage. Storage can be missing or throw (private
 * window, blocked site data), so this answers null instead.
 */
export function readStored(key: string): string | null {
	try {
		return window.localStorage.getItem(key);
	} catch {
		return null;
	}
}

/** Write `key` to localStorage, quietly doing nothing when storage throws. */
export function writeStored(key: string, value: string): void {
	try {
		window.localStorage.setItem(key, value);
	} catch {
		// Nothing to do: the value just will not survive a reload
	}
}
