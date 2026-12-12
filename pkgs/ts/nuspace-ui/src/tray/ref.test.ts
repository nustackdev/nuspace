// TrayRef's commands: the server asks, the tray store does what "Open in
// tray" and a close would. The tray's state stays the browser's.

import { afterEach, describe, expect, it } from "vitest";
import { resetRouter, setDesks, setRoles } from "../core/router";
import { applyTrayCommand } from "./ref";
import { closeTrayPane, getTrays } from "./store";

describe("TrayRef", () => {
	afterEach(() => {
		for (const id of getTrays().order) closeTrayPane(id);
	});

	it("opens a plane in the tray, in the mode it names", () => {
		window.history.replaceState(null, "", "/");
		resetRouter();
		setDesks({});
		setRoles({ home: "h", settings: "", search: "" });
		applyTrayCommand("open", { plane: "p1", mode: "side" });
		expect(getTrays().order).toEqual(["p1"]);
		expect(getTrays().mode).toBe("side");
		applyTrayCommand("open", { plane: "p2", mode: "nonsense" });
		expect(getTrays().order).toEqual(["p1", "p2"]);
		expect(getTrays().mode).toBe("side");
	});

	it("closes a plane's tray, and ignores a command naming no plane", () => {
		applyTrayCommand("open", { plane: "p1" });
		applyTrayCommand("close", {});
		expect(getTrays().order).toEqual(["p1"]);
		applyTrayCommand("close", { plane: "p1" });
		expect(getTrays().order).toEqual([]);
	});
});
