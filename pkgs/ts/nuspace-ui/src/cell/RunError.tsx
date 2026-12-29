// The error of a Run that failed, wherever it shows.

import { Alert, AlertDescription, AlertIcon, AlertTitle } from "@nustackdev/ui-kit";
import { docStatusTrace } from "../design";

export function RunError({ title, error }: { title: string; error: string }) {
	return (
		<Alert tone="danger">
			<AlertIcon />
			<div className="min-w-0 flex-1">
				<AlertTitle>{title}</AlertTitle>
				<AlertDescription className={docStatusTrace}>{error}</AlertDescription>
			</div>
		</Alert>
	);
}
