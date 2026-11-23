import type { components } from "@/features/api/generated";
import { customerGet, customerPost } from "@/features/auth/api";
import type { Bearing, Option, Quote } from "@/features/demo/fixtures";

export type ApiBearing = components["schemas"]["BearingCustomerOut"];
export type ApiQuote = components["schemas"]["QuoteCustomerOut"];
export type ApiBearingPage = components["schemas"]["BearingListCustomerOut"];
export type ApiBrand = components["schemas"]["BrandCustomerOut"];

export function mapOption(option: ApiBearing["options"][number]): Option {
  return {
    id: option.id,
    type: option.type ?? "Standard",
    brand: option.brand.name,
    brandId: option.brand.id,
    supplier: option.supplier.name,
    supplierId: option.supplier.id,
    city: null,
  };
}

export function mapBearing(bearing: ApiBearing): Bearing {
  return {
    id: bearing.id,
    number: bearing.number,
    description: bearing.description ?? "Bearing",
    options: bearing.options.map(mapOption),
  };
}

export function mapQuote(quote: ApiQuote): Quote {
  return {
    id: quote.id,
    reference: quote.reference,
    bearing: quote.bearing_number,
    option: { id: "", type: quote.type ?? "Standard", brand: quote.brand, supplier: quote.supplier, city: null },
    quantity: quote.quantity,
    createdAt: quote.created_at,
    replyVia: quote.reply_via,
    replyTo: quote.reply_to,
    isBackorder: quote.is_backorder,
  };
}

export async function searchBearings(q: string, offset = 0, brandId?: string) {
  const params = new URLSearchParams({ q, offset: String(offset), limit: "20" });
  if (brandId) params.set("brand_id", brandId);
  const response = await customerGet<ApiBearingPage>(`/api/v1/customer/bearings?${params.toString()}`);
  return { ...response, items: response.items.map(mapBearing) };
}

export async function getBearing(id: string) {
  return mapBearing(await customerGet<ApiBearing>(`/api/v1/customer/bearings/${encodeURIComponent(id)}`));
}

export async function getBrands() {
  return customerGet<ApiBrand[]>("/api/v1/customer/brands");
}

export async function checkAvailability(optionId: string, quantity: number) {
  return customerPost<components["schemas"]["AvailabilityCustomerOut"]>("/api/v1/customer/availability", { option_id: optionId, quantity });
}

export async function createQuote(input: components["schemas"]["QuoteCreateIn"], key: string) {
  return mapQuote(await customerPost<ApiQuote>("/api/v1/customer/quotes", input, { "Idempotency-Key": key }));
}

export async function listQuotes(offset = 0) {
  const response = await customerGet<components["schemas"]["QuoteListCustomerOut"]>(`/api/v1/customer/quotes?offset=${offset}&limit=20`);
  return { ...response, items: response.items.map(mapQuote) };
}

export async function getQuote(id: string) {
  return mapQuote(await customerGet<ApiQuote>(`/api/v1/customer/quotes/${encodeURIComponent(id)}`));
}
