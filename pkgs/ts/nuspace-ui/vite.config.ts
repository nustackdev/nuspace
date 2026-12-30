import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
	plugins: [react(), tailwindcss()],
	resolve: {
		alias: { "@": path.resolve(__dirname, "./src") },
		// One copy of each on the page: a second React breaks the hooks, a second
		// nu-ui has a tree store of its own.
		dedupe: ["react", "react-dom", "@softstone/ui", "@nustackdev/nu-ui"],
	},
	build: {
		outDir: "dist",
		emptyOutDir: true,
		rollupOptions: {
			output: {
				// The markdown editor's engine. It cannot be lazy:
				// a text block is live the moment the tab paints, and the
				// whole point of dropping the old textarea is that there is no
				// second rendering to show while something loads. So it stays a
				// static import, but in its own chunk -- it changes on a
				// dependency bump and never on a nuspace edit, so it caches on its
				// own clock.
				manualChunks(id: string) {
					if (id.includes("node_modules/prosemirror-")) return "prosemirror";
				},
			},
		},
	},
	server: {
		proxy: {
			"/ws": {
				target: "ws://localhost:8080",
				ws: true,
			},
			// Same origin as far as the host can tell: no changeOrigin, so the
			// upload routes' same origin checks see the page's own host.
			"/_nu": { target: "http://localhost:8080" },
			"/blobs": { target: "http://localhost:8080" },
		},
	},
});
