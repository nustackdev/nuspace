// The name of a window: kept over a reload, and never shared with a copy of it.

import { beforeEach, describe, expect, it, vi } from "vitest";

/** The names locked, by all windows of the browser. */
let held: Set<string>;

beforeEach(() => {
	held = new Set();
	window.sessionStorage.clear();
	vi.stubGlobal("navigator", {
		locks: {
			request: async (name: string, _: unknown, run: (lock: object | null) => unknown) => {
				if (held.has(name)) return run(null);
				held.add(name);
				return run({ name });
			},
		},
	});
});

/** The name a page that loads now gets. */
async function load(): Promise<string> {
	vi.resetModules();
	return (await import("./tab")).tabName();
}

describe("the name of a window", () => {
	it("is kept over a reload, and new for a copy of the window", async () => {
		const name = await load();
		expect(name).toMatch(/^[a-z0-9]{8}$/);
		held.clear();
		expect(await load()).toBe(name);
		const copy = await load();
		expect(copy).toMatch(/^[a-z0-9]{8}$/);
		expect(copy).not.toBe(name);
	});

	it("is the same where there are no locks", async () => {
		vi.stubGlobal("navigator", {});
		const open: BroadcastChannel[] = [];
		const Channel = globalThis.BroadcastChannel;
		vi.stubGlobal(
			"BroadcastChannel",
			class extends Channel {
				constructor(name: string) {
					super(name);
					open.push(this);
				}
			},
		);
		const name = await load();
		for (const channel of open.splice(0)) channel.close();
		expect(await load()).toBe(name);
		expect(await load()).not.toBe(name);
		for (const channel of open) channel.close();
	});
});
