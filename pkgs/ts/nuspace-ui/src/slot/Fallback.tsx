// What a slot shows when its plane cannot draw itself, in place of the body
// (./state.ts `set_fallback`): never a blank slot. Each says why in a line
// and offers Open in explorer, which shows the same plane read-only in this
// slot (./viewers.ts) and runs nothing:
//
//   failed    its run ended failed: the error in place
//   silent    it runs and draws nothing (an older prog)
//   protocol  it draws a PlaneRef this browser cannot read
//
// An absent plane is not one of these: there is nothing to explore
// (./Slot.tsx draws the not found line).

import {
	Alert,
	AlertDescription,
	AlertIcon,
	AlertTitle,
	Button,
	EmptyState,
} from "@nustackdev/ui-kit";
import { CELL_STATUS, docContentTrack, docPlaneAbsent, docStatusTrace } from "../design";
import type { SlotId } from "./id";
import type { Fallback as FallbackData, FallbackReason } from "./state";
import { setSlotViewer } from "./viewers";

/** What each fallback says. */
export const FALLBACK_TEXT: Record<Exclude<FallbackReason, "absent">, string> = {
	failed: "This plane failed",
	silent: "This plane draws nothing",
	protocol: "This plane needs a newer nuspace",
};

export const OPEN_IN_EXPLORER = "Open in explorer";

export function Fallback({ slot, fallback }: { slot: SlotId; fallback: FallbackData }) {
	const reason = fallback.reason === "absent" ? "silent" : fallback.reason;
	const action = (
		<Button variant="ghost" size="sm" onClick={() => setSlotViewer(slot, "explorer")}>
			{OPEN_IN_EXPLORER}
		</Button>
	);
	return (
		<div className={docPlaneAbsent} data-fallback={reason}>
			{reason === "failed" && fallback.error ? (
				<div className={docContentTrack}>
					<Alert tone={CELL_STATUS.failed.tone}>
						<AlertIcon />
						<div className="min-w-0 flex-1">
							<AlertTitle>{FALLBACK_TEXT.failed}</AlertTitle>
							<AlertDescription className={docStatusTrace}>{fallback.error}</AlertDescription>
						</div>
					</Alert>
					<div className="mt-2">{action}</div>
				</div>
			) : (
				<EmptyState className={docContentTrack} action={action}>
					{FALLBACK_TEXT[reason]}
				</EmptyState>
			)}
		</div>
	);
}
