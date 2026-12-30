import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // The API only accepts requests from this exact address, so fail loudly if the port is taken
  server: { port: 5173, strictPort: true },
});
