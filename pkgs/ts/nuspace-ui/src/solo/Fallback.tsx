// What the stage shows in place of a Page: never a blank one. Each says why
// and has the way on.

import {
	Alert,
	AlertDescription,
	AlertIcon,
	AlertTitle,
	Button,
	EmptyState,
	Spinner,
	useAfter,
} from "@nustackdev/ui-kit";
import type * as React from "react";
import { emitPages } from "../core/wire";
import { docContentTrack, docPageAbsent, docStatusTrace } from "../design";
import { openAddPage } from "../sidebar/add";
import { PageSkeleton } from "./PageSkeleton";

/** A Page that failed: its error, and Restart. */
export function Failed({ page, error }: { page: string; error: string }) {
	return (
		<div className={docPageAbsent}>
			<div className={docContentTrack}>
				<Alert tone="danger">
					<AlertIcon />
					<div className="min-w-0 flex-1">
						<AlertTitle>This page failed</AlertTitle>
						<AlertDescription className={docStatusTrace}>{error}</AlertDescription>
					</div>
				</Alert>
				<Button
					variant="ghost"
					size="sm"
					className="mt-2"
					onClick={() => emitPages("page.restart", { page })}
				>
					Restart
				</Button>
			</div>
		</div>
	);
}

function Line({ children, action }: { children: string; action: React.ReactNode }) {
	return (
		<div className={docPageAbsent}>
			<EmptyState className={docContentTrack} action={action}>
				{children}
			</EmptyState>
		</div>
	);
}

/** An address that leads nowhere. */
export function Missing() {
	return (
		<Line
			action={
				<Button asChild variant="ghost" size="sm">
					<a href="/">Go home</a>
				</Button>
			}
		>
			Nothing is at this address
		</Line>
	);
}

/** A space with no Pages. */
export function NoPages() {
	return (
		<Line
			action={
				<Button variant="ghost" size="sm" onClick={() => openAddPage()}>
					Add a page
				</Button>
			}
		>
			There are no pages yet
		</Line>
	);
}

/**
 * How long the boot may take before it says so. A first start compiles python
 * and can run ten seconds; past this a skeleton alone reads as stuck.
 */
export const BOOTING_DELAY_MS = 5000;

/** A window that knows nothing yet. */
export function Booting() {
	const slow = useAfter(true, BOOTING_DELAY_MS);
	if (!slow) return <PageSkeleton />;
	return (
		<EmptyState
			className="flex-1"
			icon={<Spinner size="lg" tone="neutral" label="Booting" />}
			description="First boot takes a little longer while everything gets ready. Almost there!"
		>
			Booting your space
		</EmptyState>
	);
}
