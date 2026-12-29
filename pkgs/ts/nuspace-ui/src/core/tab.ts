// The name of this window, which the server knows its tab by.
//
// It lives in sessionStorage, so a reload finds the same tab again. A window
// the browser duplicates starts with a copy of that, so a name also takes a
// lock, held while the window lives: who finds its name locked makes another.
// Without `navigator.locks`, as on plain http from another machine, it asks the
// other windows instead, and each answers for its own name.

const KEY = "nuspace.tab";
const LENGTH = 8;
const CHARS = "abcdefghijklmnopqrstuvwxyz0123456789";
const NAME = /^[a-z0-9]{8}$/;

function fresh(): string {
	const bytes = crypto.getRandomValues(new Uint8Array(LENGTH));
	return Array.from(bytes, (b) => CHARS[b % CHARS.length]).join("");
}

function stored(): string | null {
	try {
		const name = window.sessionStorage.getItem(KEY);
		return name && NAME.test(name) ? name : null;
	} catch {
		return null;
	}
}

function store(name: string): void {
	try {
		window.sessionStorage.setItem(KEY, name);
	} catch {
		// Storage is off: the name lasts as long as the page.
	}
}

/** How long a window may take to say that a name is its own. */
const ANSWER_MS = 200;

/** `take`, by asking the other windows. */
function ask(name: string): Promise<boolean> {
	const channel = new BroadcastChannel(`${KEY}.${name}`);
	return new Promise((resolve) => {
		const answer = (free: boolean) => {
			clearTimeout(late);
			if (free) channel.onmessage = ({ data }) => data === "whose" && channel.postMessage("mine");
			else channel.close();
			resolve(free);
		};
		const late = setTimeout(answer, ANSWER_MS, true);
		channel.onmessage = ({ data }) => data === "mine" && answer(false);
		channel.postMessage("whose");
	});
}

/** Whether this window has `name` now, to keep until it closes. */
function take(name: string): Promise<boolean> {
	if (!navigator.locks) return ask(name);
	return new Promise((resolve) => {
		navigator.locks
			.request(`${KEY}.${name}`, { ifAvailable: true }, (lock) => {
				resolve(lock !== null);
				return lock ? new Promise<void>(() => {}) : undefined;
			})
			// Locks are refused here: the same as having none.
			.catch(() => resolve(ask(name)));
	});
}

async function claim(): Promise<string> {
	let name = stored() ?? fresh();
	while (!(await take(name))) name = fresh();
	store(name);
	return name;
}

let claimed: Promise<string> | null = null;

/** The name of this window, the same for as long as it lives. */
export function tabName(): Promise<string> {
	claimed ??= claim();
	return claimed;
}
