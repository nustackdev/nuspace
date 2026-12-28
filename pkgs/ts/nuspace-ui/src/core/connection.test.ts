// What the tab sends while offline: refused, never queued, and told once per
// outage, whether the action went out alone or in the outbox's batch.

import { type Frame, OP_ERROR, OPS } from "@nustackdev/ui-core";
import { describe, expect, it } from "vitest";
import { offlineGate } from "./connection";

describe("the offline gate", () => {
	it("refuses every action offline with one toast per outage, batches too", () => {
		let live = false;
		const written: Frame[] = [];
		let told = 0;
		let takenBack = 0;
		const gate = offlineGate(
			() => live,
			(f) => written.push(f),
			() => {
				told += 1;
				return () => {
					takenBack += 1;
				};
			},
		);
		gate.send({ op: OPS.batch, ref: [], payload: [] });
		expect(told).toBe(1);
		gate.send({ op: OPS.notify, ref: ["a"], payload: {} });
		gate.send({ op: OPS.batch, ref: [], payload: [] });
		expect(told).toBe(1);
		expect(written).toEqual([]);
		expect(takenBack).toBe(0);

		live = true;
		gate.reset();
		expect(takenBack).toBe(1);
		const f = { op: OPS.notify, ref: ["a"], payload: {} };
		gate.send(f);
		expect(written).toEqual([f]);

		live = false;
		gate.send({ op: OPS.notify, ref: ["a"], payload: {} });
		expect(told).toBe(2);
		expect(written).toEqual([f]);
	});

	it("tells nothing for what only the server reads", () => {
		let told = 0;
		const gate = offlineGate(
			() => false,
			() => {},
			() => {
				told += 1;
				return () => {};
			},
		);
		gate.send({ op: OP_ERROR, ref: ["a"], payload: {} });
		expect(told).toBe(0);
	});
});
