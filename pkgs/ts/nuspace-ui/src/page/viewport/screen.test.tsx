// Viewport's screen: `viewport.resized` is sent as the size lands and when
// it moves (not when it stays), kept for the `viewport.size` read, and only
// while `viewport.screen.enabled`.

import { describe, expect, it } from "vitest";
import { VIEWPORT } from "../../core/wire";
import { useScreen } from "./screen";
import { box, draw, events, grow, mount, PATH, read } from "./viewport.testing";

const screen = (on: boolean) => (vp: Parameters<typeof useScreen>[1]) => useScreen(PATH, vp, on);

describe("viewport.resized and the viewport.size read", () => {
	it("sends the size as it lands and when it moves, and keeps it for the read", () => {
		mount(screen(false));
		draw(screen(true));
		expect(events()).toEqual([[VIEWPORT.resized, { w: 400, h: 100 }]]);
		box.width = 300;
		grow(100);
		expect(events().at(-1)).toEqual([VIEWPORT.resized, { w: 300, h: 100 }]);
		expect(read(VIEWPORT.size)).toEqual({ w: 300, h: 100 });
	});

	it("sends nothing when the size stays", () => {
		mount(screen(false));
		draw(screen(true));
		grow(500);
		expect(events()).toHaveLength(1);
	});

	it("sends nothing with the switch off", () => {
		mount(screen(false));
		draw(screen(false));
		expect(events()).toEqual([]);
	});
});
