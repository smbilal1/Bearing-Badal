import { readFile, writeFile } from "node:fs/promises";
import openapiTS, { astToString } from "openapi-typescript";

const source = process.env.OPENAPI_SCHEMA_FILE
  ? JSON.parse(await readFile(process.env.OPENAPI_SCHEMA_FILE, "utf8"))
  : await fetch(
      `${process.env.BACKEND_URL ?? "http://127.0.0.1:8000"}/openapi.json`,
    ).then((r) => {
      if (!r.ok) throw new Error(`OpenAPI failed: ${r.status}`);
      return r.json();
    });
source.paths = Object.fromEntries(
  Object.entries(source.paths).filter(([path]) =>
    path.startsWith("/api/v1/admin/"),
  ),
);
if (!Object.keys(source.paths).length)
  throw new Error("No admin endpoints in this schema.");
await writeFile("src/lib/generated.ts", astToString(await openapiTS(source)));
console.log("Generated admin API types.");
