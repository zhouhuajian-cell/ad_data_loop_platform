import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  base: "/v2/",
  plugins: [vue()],
  build: {
    outDir: "../dashboard/v2",
    emptyOutDir: true,
    sourcemap: false,
  },
});
