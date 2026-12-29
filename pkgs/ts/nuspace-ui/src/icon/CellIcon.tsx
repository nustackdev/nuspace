// A Cell's icon: its own when it reads, else what ./defaults.ts has for its kind.

import { Icon, type IconSize } from "@nustackdev/ui-kit";
import { useRecipes } from "../core/recipes";
import type { Look } from "../core/wire";
import { cellIcon } from "./defaults";

export function CellIcon({
	id,
	look,
	size,
	className,
}: {
	id: string;
	look: Look;
	size?: IconSize;
	className?: string;
}) {
	const recipes = useRecipes("block");
	return (
		<Icon
			icon={look.icon}
			fallback={cellIcon(look, id, recipes)}
			size={size}
			className={className}
		/>
	);
}
