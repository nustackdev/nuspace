// The dot of a Cell: green while its last Run goes, red once that failed until
// it runs again, and none otherwise. Its label and title say it in words.

import { StatusDot } from "@nustackdev/ui-kit";
import { inWords, useLastRun } from "../core/lastRuns";

export function RunDot({ cell }: { cell: string }) {
	const run = useLastRun(cell);
	if (run?.state !== "going" && run?.state !== "failed") return null;
	const words = inWords(run);
	return <StatusDot tone={run.state === "going" ? "ok" : "danger"} label={words} title={words} />;
}
