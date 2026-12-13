import { toast } from "@nustackdev/ui-kit";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { onCreated } from "../space/create";
import { restoreNodes } from "../space/ref";
import { applyToastWrite, deletedCells, deletedPlane } from "./toast";

vi.mock("@nustackdev/ui-kit", async (real) => ({
	...(await real<typeof import("@nustackdev/ui-kit")>()),
	toast: vi.fn(),
}));
vi.mock("../space/ref", () => ({ restoreNodes: vi.fn() }));

/** The action of the one toast shown, clicked. */
function undo(): void {
	const [[shown]] = vi.mocked(toast).mock.calls;
	shown.action?.onClick();
}

describe("ToastRef", () => {
	beforeEach(() => vi.clearAllMocks());

	it("shows a failed interaction's type and message as a danger toast", () => {
		applyToastWrite({ op: "show", type: "Refused", message: "plane home is a system plane" });
		expect(toast).toHaveBeenCalledExactlyOnceWith({
			tone: "danger",
			title: "Refused",
			description: "plane home is a system plane",
		});
	});

	it("hands a created write to what waits on its token, once, and never toasts it", () => {
		const then = vi.fn();
		onCreated("t1", then);
		applyToastWrite({ op: "created", token: "t1", id: "quiet-lynx-a1b2c3", name: "notes" });
		applyToastWrite({ op: "created", token: "t1", id: "quiet-lynx-a1b2c3", name: "notes" });
		expect(then).toHaveBeenCalledExactlyOnceWith("quiet-lynx-a1b2c3", "notes");
		expect(toast).not.toHaveBeenCalled();
	});

	it("calls nothing for a create that made nothing", () => {
		const then = vi.fn();
		onCreated("t2", then);
		applyToastWrite({ op: "created", token: "t2", id: "", name: "" });
		expect(then).not.toHaveBeenCalled();
	});

	it("ignores any other write", () => {
		applyToastWrite({ op: "noise" });
		applyToastWrite(null);
		expect(toast).not.toHaveBeenCalled();
	});

	it("toasts a cells delete with an Undo that is SpaceRef's restore", () => {
		deletedCells(["a", "b"], "p");
		expect(vi.mocked(toast).mock.calls[0][0].title).toBe("2 cells deleted");
		undo();
		expect(restoreNodes).toHaveBeenCalledWith(["a", "b"], "p");
	});

	it("says one cell, and a plane's delete undoes by its id under its parent", () => {
		deletedCells(["a"], "p");
		expect(vi.mocked(toast).mock.calls[0][0].title).toBe("Cell deleted");
		vi.mocked(toast).mockClear();
		deletedPlane("p", "space", "Notes");
		expect(vi.mocked(toast).mock.calls[0][0]).toMatchObject({
			title: "Plane deleted",
			description: "Notes",
		});
		undo();
		expect(restoreNodes).toHaveBeenCalledWith(["p"], "space");
	});

	it("toasts nothing for no cells", () => {
		deletedCells([], "p");
		expect(toast).not.toHaveBeenCalled();
	});
});
