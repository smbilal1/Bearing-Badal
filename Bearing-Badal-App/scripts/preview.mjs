import { spawn } from "node:child_process";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
const require = createRequire(import.meta.url);
const native = process.argv.includes("--native");
const cli = join(dirname(require.resolve("expo/package.json")), "bin", "cli");
const child = spawn(
  process.execPath,
  [
    cli,
    "start",
    ...(native ? ["--go", "--lan"] : ["--web", "--localhost"]),
    "--port",
    process.env.PREVIEW_PORT ?? "8081",
  ],
  {
    stdio: "inherit",
    env: {
      ...process.env,
      APP_ENV: "development",
      EXPO_PUBLIC_DEMO_MODE: "true",
    },
  },
);
child.on("exit", (code) => {
  process.exitCode = code ?? 1;
});
child.on("error", (error) => {
  console.error(error.message);
  process.exitCode = 1;
});
