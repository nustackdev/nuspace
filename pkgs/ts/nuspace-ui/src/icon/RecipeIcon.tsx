// A recipe's icon: its own when it reads, else a document.
//
// One sugar: the empty page's recipe (`nuspace.page`) shuffles a gricon every
// `SHUFFLE_MS`, since the page it makes gets a gricon of its own, unknown
// until made. With reduced motion it keeps its stored icon, still.

import { Icon, type IconSize } from "@softstone/ui";
import { useEffect, useState } from "react";
import { EMPTY_PAGE, RECIPE_ICON, shuffleGricon } from "./defaults";

/** How often the empty page's gricon changes, in ms. */
export const SHUFFLE_MS = 500;

export type RecipeIconProps = {
	/** The id of the recipe. */
	recipe: string;
	/** The stored icon as it came off the wire. "", absent or junk for none. */
	icon: unknown;
	size?: IconSize;
	className?: string;
};

/** How many times it changed so far, off the clock, so that all on the screen show the same one. */
const now = () => Math.floor(Date.now() / SHUFFLE_MS);

/** `now()`, live while `on` and motion is welcome; null otherwise. */
function useShuffle(on: boolean): number | null {
	const [tick, setTick] = useState<number | null>(null);
	useEffect(() => {
		if (!on || window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) {
			setTick(null);
			return;
		}
		setTick(now());
		const timer = window.setInterval(() => setTick(now()), SHUFFLE_MS / 4);
		return () => window.clearInterval(timer);
	}, [on]);
	return tick;
}

export function RecipeIcon({ icon, recipe, ...rest }: RecipeIconProps) {
	const tick = useShuffle(recipe === EMPTY_PAGE);
	const own = typeof icon === "string" ? icon : undefined;
	return <Icon icon={tick === null ? own : shuffleGricon(tick)} fallback={RECIPE_ICON} {...rest} />;
}
