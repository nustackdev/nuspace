import path from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
	plugins: [react()],
	resolve: {
		alias: { "@": path.resolve(__dirname, "./src") },
		dedupe: ["react", "react-dom", "@softstone/ui", "@nustackdev/nu-ui"],
	},
	test: {
		// nu-ui reads import.meta.env, which only a module that goes through vite has.
		server: { deps: { inline: [/@nustackdev\/nu-ui/] } },
		// jsdom, because the keyboard between blocks is a DOM ordering claim
		// and there is no other way to check it.
		// It lays nothing out, so anything that needs real geometry --
		// `endOfTextblock`, `coordsAtPos` -- is out of reach here and is
		// covered by hand in a browser instead.
		environment: "jsdom",
		include: ["src/**/*.test.{ts,tsx}"],
	},
});
