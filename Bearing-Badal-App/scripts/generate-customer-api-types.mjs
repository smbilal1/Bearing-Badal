import { spawn } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const projectRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
if (process.env.APP_ENV === "production") {
  throw new Error("Generate API types from a non-production backend only.");
}

async function loadSchema() {
  if (process.env.OPENAPI_SCHEMA_FILE) {
    const path = resolve(projectRoot, process.env.OPENAPI_SCHEMA_FILE);
    return JSON.parse(await readFile(path, "utf8"));
  }

  let origin = process.env.EXPO_PUBLIC_API_URL;
  if (!origin) {
    try {
      const localEnv = await readFile(join(projectRoot, ".env.local"), "utf8");
      origin = localEnv
        .split(/\r?\n/)
        .map((line) => line.match(/^\s*EXPO_PUBLIC_API_URL\s*=\s*(.*?)\s*$/)?.[1])
        .find(Boolean)
        ?.replace(/^(["'])(.*)\1$/, "$2");
    } catch {
      // The URL can also be supplied directly in the environment.
    }
  }
  if (!origin) throw new Error("Set EXPO_PUBLIC_API_URL to a non-production API origin.");
  const url = new URL(origin);
  if (url.pathname !== "/" || url.search || url.hash || url.username || url.password) {
    throw new Error("EXPO_PUBLIC_API_URL must be an API origin.");
  }
  const response = await fetch(new URL("/openapi.json", url), {
    signal: AbortSignal.timeout(15_000),
  });
  if (!response.ok) throw new Error(`OpenAPI request failed (${response.status}).`);
  return response.json();
}

function customerSchema(source) {
  const paths = Object.fromEntries(
    Object.entries(source.paths ?? {}).filter(([path]) =>
      path.startsWith("/api/v1/customer/"),
    ),
  );
  if (!Object.keys(paths).length) {
    throw new Error("The OpenAPI document contains no customer API routes.");
  }

  const allSchemas = source.components?.schemas ?? {};
  const usedSchemas = new Set();
  const findReferences = (value) => {
    if (value === undefined) return;
    const serialized = JSON.stringify(value);
    for (const match of serialized.matchAll(/#\/components\/schemas\/([^"/]+)/g)) {
      usedSchemas.add(match[1].replaceAll("~1", "/").replaceAll("~0", "~"));
    }
  };

  findReferences(paths);
  for (const name of usedSchemas) findReferences(allSchemas[name]);
  while (true) {
    const before = usedSchemas.size;
    for (const name of usedSchemas) findReferences(allSchemas[name]);
    if (usedSchemas.size === before) break;
  }

  const schemas = Object.fromEntries(
    [...usedSchemas].filter((name) => allSchemas[name]).map((name) => [name, allSchemas[name]]),
  );
  return {
    openapi: source.openapi,
    info: { title: "Bearing Badal Customer API", version: source.info?.version ?? "unknown" },
    servers: source.servers,
    paths,
    components: {
      ...(Object.keys(schemas).length ? { schemas } : {}),
      ...(source.components?.securitySchemes
        ? { securitySchemes: source.components.securitySchemes }
        : {}),
    },
  };
}

const filtered = customerSchema(await loadSchema());
const tempDir = await mkdtemp(join(tmpdir(), "bearing-badal-openapi-"));
const tempSchema = join(tempDir, "customer.openapi.json");
const output = join(projectRoot, "src/features/api/generated.ts");
await writeFile(tempSchema, JSON.stringify(filtered));

try {
  const cli = join(projectRoot, "node_modules/openapi-typescript/bin/cli.js");
  await new Promise((resolvePromise, reject) => {
    const child = spawn(process.execPath, [cli, tempSchema, "--output", output], {
      cwd: projectRoot,
      stdio: "inherit",
    });
    child.once("error", reject);
    child.once("exit", (code) =>
      code === 0 ? resolvePromise(undefined) : reject(new Error(`Type generation exited ${code}.`)),
    );
  });
} finally {
  await rm(tempDir, { recursive: true, force: true });
}
