// WebSocket lifecycle for the nuspace shell.
//
// Mirror of nudle's connect hook, kept local so nuspace ships a standalone
// bundle. Owns: connect, decode inbound frames, backoff-with-jitter reconnect,
// refusing what is sent while offline, clean teardown.
//
// Nothing is queued. A frame sent while the socket is down, or before the new
// session booted (its first frame, the root `remove`), is dropped, and one
// toast says so until nuspace is back: an action replayed into a session that never
// saw what it acted on is worse than one refused. The new session draws the
// whole tree again, from what the tab of this window (./tab.ts) keeps.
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
import { dismissToast, toast, tree } from "@nustackdev/ui-kit";
import { useEffect, useSyncExternalStore } from "react";
import { landed } from "./frames";
import { tabName } from "./tab";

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

/** Says so until it is taken back: a text typed on meanwhile would be lost too. */
function tellOffline(): () => void {
	const told = toast({
		tone: "danger",
		title: "Offline",
		description: "Nothing you do or type now is kept, until nuspace is back.",
		duration: Number.POSITIVE_INFINITY,
	});
	return () => dismissToast(told);
}

/**
 * The tab's sender: a frame goes through `write` while `live()`, and is
 * refused otherwise. An action refused (a notify, or the outbox's `batch` of
 * them) is told once per outage, however much is refused in it; `reset` ends
 * the outage and takes back what was told. What only the server's state reads (an answer, an
 * error back) has no one to tell.
 */
export function offlineGate(
	live: () => boolean,
	write: (f: Frame) => void,
	tell: () => () => void = tellOffline,
): { send: (f: Frame) => void; reset: () => void } {
	let told: (() => void) | null = null;
	return {
		send: (f) => {
			if (live()) {
				write(f);
				return;
			}
			if ((f.op !== OPS.notify && f.op !== OPS.batch) || told) return;
			told = tell();
		},
		reset: () => {
			told?.();
			told = null;
		},
	};
}

function wsUrl(tab: string): string {
	const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
	return `${proto}//${window.location.host}/ws?tab=${tab}`;
}

/**
 * Opens `/ws` and wires the tree store's send/dispatch. Call it once, at the
 * top. It returns nothing on purpose: the status goes to whoever draws it
 * through `useConnectionStatus`, so a reconnect does not re-render the shell.
 */
export function useNuspaceConnection(): void {
	useEffect(() => {
		let ws: WebSocket | null = null;
		let attempts = 0;
		let retryTimer: ReturnType<typeof setTimeout> | null = null;
		let intentionalClose = false;
		// The open socket's session has booted: its first frame landed.
		let booted = false;
		const live = () => !!ws && ws.readyState === WebSocket.OPEN && booted;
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

		const connect = async () => {
			retryTimer = null;
			const tab = await tabName();
			if (intentionalClose) return;
			setStatus(attempts === 0 ? "connecting" : "reconnecting");
			ws = new WebSocket(wsUrl(tab));
			ws.binaryType = "arraybuffer";
			ws.addEventListener("open", () => {
				attempts = 0;
				booted = false;
				// A new socket is a new server session, which runs the program
				// afresh and watches what it listens to again. Nothing the old
				// one watched carries over.
				tree.unwatchAll();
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
				// takes what this tab sends, and only from here it says so.
				if (!booted) {
					booted = true;
					setStatus("connected");
					gate.reset();
				}
				tree.dispatch(frame);
				landed();
			});
		};

		connect();

		return () => {
			intentionalClose = true;
			if (retryTimer !== null) clearTimeout(retryTimer);
			tree.setSender(null);
			if (ws) ws.close(1000, "client teardown");
		};
	}, []);
}
