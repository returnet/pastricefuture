import { chartData } from "./scripts/chart-data.mjs";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
export default defineConfig({
  base: "./",
  plugins: [react(), chartData()],
  build: {
    assetsInlineLimit: 0,
    rolldownOptions: {
      output: {
        // Keep the development notes at a stable URL across revisions, outside immutable assets.
        assetFileNames: ({ names }) =>
          names.includes("incheon-midu.pdf")
            ? "incheon-midu.pdf"
            : "assets/[name]-[hash][extname]",
      },
    },
  },
});
