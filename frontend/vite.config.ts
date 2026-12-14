import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// Dev-server settings are read from frontend/.env* files. They have no
// VITE_ prefix, so they're never bundled into the client code.
function requireEnv(env: Record<string, string>, name: string): string {
  const value = env[name];

  if (!value) {
    throw new Error(`${name} must be set in frontend/.env.local`);
  }

  return value;
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");

  return {
    plugins: [react(), tailwindcss()],
    server: {
      host: requireEnv(env, "DEV_SERVER_HOST"),
      port: Number(requireEnv(env, "DEV_SERVER_PORT")),
      strictPort: true,
      proxy: {
        "/api": {
          target: requireEnv(env, "API_PROXY_TARGET"),
          changeOrigin: true,
        },
      },
    },
  };
});
