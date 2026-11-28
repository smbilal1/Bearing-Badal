// The API paths pages load their data from. Pages and the prefetcher both build them here, so a
// prefetched page is exactly the cache entry the page then reads (query() drops empty values
// but keeps offset=0, so hand-written strings would not match).
import { load, prefetch, query } from "./api";

export const PAGE_SIZE = 25;
export const OVERVIEW_PATH = "admin/overview";

export function customersPath(filters: {
  q?: string;
  status?: string;
  offset?: number;
}) {
  return `admin/customers?${query({ q: filters.q, status: filters.status, offset: filters.offset ?? 0, limit: PAGE_SIZE })}`;
}

export type QuoteArgs = Record<string, string | undefined>;
export function quotesPath(args: QuoteArgs, offset = 0) {
  return `admin/quotes?${query({ ...args, offset, limit: PAGE_SIZE })}`;
}

export type CatalogResource = "bearings" | "options" | "brands" | "suppliers";
export function catalogPath(
  resource: CatalogResource,
  filters: {
    q?: string;
    is_active?: string;
    bearing_id?: string;
    brand_id?: string;
    supplier_id?: string;
    offset?: number;
  } = {},
) {
  const filtered = resource === "bearings" || resource === "options";
  return `admin/${resource}?${query({
    q: resource === "options" ? undefined : filters.q,
    is_active: filters.is_active,
    bearing_id: resource === "options" ? filters.bearing_id : undefined,
    brand_id: filtered ? filters.brand_id : undefined,
    supplier_id: filtered ? filters.supplier_id : undefined,
    offset: filters.offset ?? 0,
    limit: PAGE_SIZE,
  })}`;
}

export function detailPath(resource: string, id: string) {
  return `admin/${resource}/${id}`;
}

/** Prefetch the data of the page a sidebar link opens (on hover/focus). */
export function prefetchPage(href: string) {
  PAGE_DATA[href]?.forEach(prefetch);
}

/** The first page each sidebar link opens, for prefetching. */
export const PAGE_DATA: Record<string, string[]> = {
  "/overview": [OVERVIEW_PATH],
  "/quotes": [quotesPath({})],
  "/customers": [customersPath({})],
  "/catalog/bearings": [catalogPath("bearings")],
  "/catalog/options": [catalogPath("options")],
  "/catalog/brands": [catalogPath("brands")],
  "/catalog/suppliers": [catalogPath("suppliers")],
};

const WARM_ORDER = [
  "/overview",
  "/quotes",
  "/customers",
  "/catalog/options",
  "/catalog/bearings",
  "/catalog/brands",
  "/catalog/suppliers",
];
/** After sign-in: fetch the first page of each main screen in the background, two at a time
 * (Overview first), so most clicks find their data already there. */
export async function warmWorkspace() {
  const queue = WARM_ORDER.flatMap((page) => PAGE_DATA[page] ?? []);
  const worker = async () => {
    for (let path = queue.shift(); path; path = queue.shift()) await load(path);
  };
  await Promise.all([worker(), worker()]);
}
