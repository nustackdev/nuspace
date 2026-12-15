// WebSocket lifecycle for the nuspace shell.
//
// Mirror of nudle's connect hook, kept local so nuspace ships a standalone
// bundle. Owns: connect, decode inbound frames, backoff-with-jitter reconnect,
// refusing what is sent while offline, clean teardown.
//
// Nothing is queued. A frame sent while the socket is down, or before the new
// session booted (its first frame, the root `remove`), is dropped with one
// toast for the whole outage: an action replayed into a session that never
// saw what it acted on is worse than one refused. What the new session needs
// to know the browser says again from its own state once it boots: the open
// slots (`slots.open`), every row it holds (SpaceRef `watch`), the open
// folds (`plane.expand`), each watch gated on the server listening.
//
// The status is browser state and not a node. It is a fact about the socket,
// not about the space, so it has no business in a tree the server writes: a
// reconnect would be the one thing in there nobody on the other end knows
// about. The tree store owns state and dispatch; this owns transport.
//
// Who opens the socket and who reads the status are two different questions,
// so they are two hooks. `useNuspaceConnection` owns the socket and is called
// once, at the top; `useConnectionStatus` is anybody else, and the status
// lives in a module-level store so reading it cannot open a second socket.
// Same shape as ./theme.ts.

import { decode, encode, type Frame, OPS } from "@nustackdev/ui-core";
import { toast, tree } from "@nustackdev/ui-kit";
import { useEffect, useSyncExternalStore } from "react";
import { heardWatches } from "./watched";

const BACKOFF_BASE_MS = 250;
const BACKOFF_CAP_MS = 10_000;

export type Status = "connecting" | "connected" | "disconnected" | "reconnecting";

const subscribers = new Set<() => void>();

let current: Status = "connecting";

function setStatus(status: Status): void {
	if (status === current) return;
	current = status;
	for (const cb of subscribers) cb();
}

function subscribe(cb: () => void): () => void {
	subscribers.add(cb);
	return () => subscribers.delete(cb);
}

function getStatus(): Status {
	return current;
}

/** What the socket is doing right now. Safe anywhere; opens nothing. */
export function useConnectionStatus(): Status {
	return useSyncExternalStore(subscribe, getStatus, getStatus);
}

/** Whether a frame sent now goes out: the socket open and its session booted. */
let sendable: () => boolean = () => true;

/** Whether a frame sent now goes out, or is refused as offline. True with no socket (a test). */
export function online(): boolean {
	return sendable();
}

function tellOffline(): void {
	toast({
		tone: "danger",
		title: "Offline",
		description: "Not sent: nuspace is reconnecting. Try again once it is back.",
	});
}

/**
 * The tab's sender: a frame goes through `write` while `live()`, and is
 * refused otherwise. An action refused (a notify, or the outbox's `batch` of
 * them) is told once per outage, however much is refused in it; `reset`
 * starts the next outage. What only the server's state reads (an answer, an
 * error back) has no one to tell.
 */
export function offlineGate(
	live: () => boolean,
	write: (f: Frame) => void,
	tell: () => void = tellOffline,
): { send: (f: Frame) => void; reset: () => void } {
	let told = false;
	return {
		send: (f) => {
			if (live()) {
				write(f);
				return;
			}
			if ((f.op !== OPS.notify && f.op !== OPS.batch) || told) return;
			told = true;
			tell();
		},
		reset: () => {
			told = false;
		},
	};
}

function wsUrl(): string {
	const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
	return `${proto}//${window.location.host}/ws`;
}

/**
 * Opens `/ws` and wires the tree store's send/dispatch. Call it once, at the
 * top. It returns nothing on purpose: the status goes to whoever draws it
 * through `useConnectionStatus`, so a reconnect does not re-render the shell.
 *
 * `admits` is asked about every inbound frame before it is dispatched; one it
 * refuses is dropped. Transport does not know why, the caller does. `heard`
 * is told of every frame once it was dispatched.
 */
export function useNuspaceConnection(
	admits: (frame: Frame) => boolean = () => true,
	heard: (frame: Frame) => void = () => {},
): void {
	// biome-ignore lint/correctness/useExhaustiveDependencies: opened once; `admits` and `heard` are module functions.
	useEffect(() => {
		let ws: WebSocket | null = null;
		let attempts = 0;
		let retryTimer: ReturnType<typeof setTimeout> | null = null;
		let intentionalClose = false;
		// The open socket's session has booted: its first frame landed.
		let booted = false;
		const live = () => !!ws && ws.readyState === WebSocket.OPEN && booted;
		sendable = live;
		const gate = offlineGate(live, (f) => ws?.send(encode(f)));
		tree.setSender(gate.send);

		const scheduleReconnect = () => {
			if (intentionalClose) return;
			attempts += 1;
			const exp = Math.min(BACKOFF_CAP_MS, BACKOFF_BASE_MS * 2 ** (attempts - 1));
			const delay = Math.floor(Math.random() * exp);
			setStatus("reconnecting");
			retryTimer = setTimeout(connect, delay);
		};

		const connect = () => {
			retryTimer = null;
			if (intentionalClose) return;
			setStatus(attempts === 0 ? "connecting" : "reconnecting");
			ws = new WebSocket(wsUrl());
			ws.binaryType = "arraybuffer";
			ws.addEventListener("open", () => {
				attempts = 0;
				booted = false;
				setStatus("connected");
				// A new socket is a new server session, which runs the program
				// afresh and watches what it listens to again. Nothing the old
				// one watched carries over.
				tree.unwatchAll();
				heardWatches();
			});
			ws.addEventListener("close", (ev) => {
				booted = false;
				if (intentionalClose || ev.code === 1000 || ev.code === 1001) {
					setStatus("disconnected");
					return;
				}
				scheduleReconnect();
			});
			ws.addEventListener("message", (event) => {
				const frame = decode(event.data as ArrayBuffer);
				// The session's boot opens with the root's erase: from here it
				// takes what this tab sends.
				if (!booted) {
					booted = true;
					gate.reset();
				}
				if (!admits(frame)) return;
				tree.dispatch(frame);
				heardWatches(frame);
				heard(frame);
			});
		};

		connect();

		return () => {
			intentionalClose = true;
			if (retryTimer !== null) clearTimeout(retryTimer);
			tree.setSender(null);
			sendable = () => true;
			if (ws) ws.close(1000, "client teardown");
		};
	}, []);
}
