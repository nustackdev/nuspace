import { menuHit } from "../design";
import { menuMatch } from "./rank";

/** `text`, the part that `query` matched lit. */
export function Lit({ text, query }: { text: string; query: string }) {
	const hit = menuMatch(query, text);
	if (!hit) return text;
	const [from, to] = hit;
	return (
		<>
			{text.slice(0, from)}
			<mark className={menuHit}>{text.slice(from, to)}</mark>
			{text.slice(to)}
		</>
	);
}
