import { defineConfig } from "vite"
import { readFileSync, writeFileSync } from "node:fs"
import { createHash } from "node:crypto"
export default defineConfig(({ mode }) => ({
  plugins:
    mode === "admin"
      ? []
      : [
          {
            name: "chat-shell",
            apply: "build",
            enforce: "post",
            writeBundle({ dir }, bundle) {
              const assets = [
                "/mark.svg",
                "/trail.svg",
                "/manifest.webmanifest",
                "/app-192.png",
                "/app-512.png",
                ...Object.keys(bundle)
                  .filter((k) => k.startsWith("assets/") && /\.(js|css|woff2)$/.test(k))
                  .map((k) => "/" + k),
              ]
              const worker = readFileSync("worker.js", "utf8")
              const hash = createHash("sha256").update(worker)
              for (const path of [...assets, "/index.html"])
                hash.update(path).update(readFileSync(dir + path))
              writeFileSync(
                dir + "/sw.js",
                "const assets=" +
                  JSON.stringify(["/", ...assets]) +
                  ", version='dg-shell-" +
                  hash.digest("hex") +
                  "';\n" +
                  worker,
              )
            },
          },
        ],
  build: mode === "admin" ? { outDir: "dist-admin", rollupOptions: { input: "admin.html" } } : {},
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api/": { target: "http://127.0.0.1:8000", rewrite: (path) => path.slice(4), timeout: 610000 },
    },
  },
}))
