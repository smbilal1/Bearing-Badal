import type { components } from "@/features/api/generated";
import { customerGet, customerPost } from "@/features/auth/api";

export type ApiBearing = components["schemas"]["BearingCustomerOut"];
export type ApiBearingSearch = components["schemas"]["BearingSearchCustomerOut"];
export type ApiBearingListing = components["schemas"]["BearingListingCustomerOut"];
export type ApiBearingOption = components["schemas"]["BearingOptionCustomerOut"];
export type ApiBrand = components["schemas"]["BrandCustomerOut"];
export type ApiQuote = components["schemas"]["QuoteCustomerOut"];
export type ApiQuoteList = components["schemas"]["QuoteListCustomerOut"];

export type Brand = {
  id: string;
  name: string;
};

export type BearingCard = {
  optionId: string;
  bearingId: string;
  bearingNumber: string;
  description: string | null;
  brand: Brand;
  type: string | null;
  city: string | null;
};

export type SearchFilters = {
  brands: Brand[];
  cities: string[];
};

export type SearchResult = {
  items: BearingCard[];
  total: number;
  filters: SearchFilters;
};

export type BearingOption = {
  id: string;
  type: string;
  city: string | null;
  brand: Brand;
};

export type BearingDetail = {
  id: string;
  number: string;
  description: string;
  options: BearingOption[];
};

export type Quote = {
  id: string;
  reference: string;
  status: components["schemas"]["QuoteStatus"];
  bearing: string;
  brand: string;
  type: string;
  quantity: number;
  createdAt: string;
  replyVia: components["schemas"]["ReplyVia"];
  replyTo: string;
  isBackorder: boolean;
  note: string | null;
};

export function validQuantity(value: string): number | null {
  if (!/^\d+$/.test(value.trim())) return null;
  const quantity = Number(value);
  return Number.isSafeInteger(quantity) && quantity >= 1 && quantity <= 100000
    ? quantity
    : null;
}

function mapListing(item: ApiBearingListing): BearingCard {
  return {
    optionId: item.option_id,
    bearingId: item.bearing_id,
    bearingNumber: item.bearing_number,
    description: item.description,
    brand: { id: item.brand.id, name: item.brand.name },
    type: item.type,
    city: item.city,
  };
}

function mapOption(option: ApiBearingOption): BearingOption {
  return {
    id: option.id,
    type: option.type ?? "Standard",
    city: option.city,
    brand: { id: option.brand.id, name: option.brand.name },
  };
}

export function mapBearing(bearing: ApiBearing): BearingDetail {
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
    status: quote.status,
    bearing: quote.bearing_number,
    brand: quote.brand,
    type: quote.type ?? "Standard",
    quantity: quote.quantity,
    createdAt: quote.created_at,
    replyVia: quote.reply_via,
    replyTo: quote.reply_to,
    isBackorder: quote.is_backorder,
    note: quote.note,
  };
}

export async function searchBearings({
  q,
  brandId,
  city,
  offset = 0,
  limit = 20,
}: {
  q?: string;
  brandId?: string;
  city?: string;
  offset?: number;
  limit?: number;
}): Promise<SearchResult> {
  const params = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  });
  if (q) params.set("q", q);
  if (brandId) params.set("brand_id", brandId);
  if (city) params.set("city", city);
  const response = await customerGet<ApiBearingSearch>(
    `/api/v1/customer/bearings?${params.toString()}`,
  );
  return {
    items: response.items.map(mapListing),
    total: response.total,
    filters: {
      brands: response.filters.brands.map((brand) => ({
        id: brand.id,
        name: brand.name,
      })),
      cities: response.filters.cities,
    },
  };
}

export async function getBearing(id: string): Promise<BearingDetail> {
  return mapBearing(
    await customerGet<ApiBearing>(
      `/api/v1/customer/bearings/${encodeURIComponent(id)}`,
    ),
  );
}

export async function getBrands(): Promise<Brand[]> {
  return customerGet<ApiBrand[]>("/api/v1/customer/brands");
}

export async function checkAvailability(optionId: string, quantity: number) {
  return customerPost<components["schemas"]["AvailabilityCustomerOut"]>(
    "/api/v1/customer/availability",
    { option_id: optionId, quantity },
  );
}

export async function createQuote(
  input: components["schemas"]["QuoteCreateIn"],
  idempotencyKey: string,
): Promise<Quote> {
  return mapQuote(
    await customerPost<ApiQuote>("/api/v1/customer/quotes", input, {
      "Idempotency-Key": idempotencyKey,
    }),
  );
}

export async function listQuotes(offset = 0, limit = 20) {
  const params = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  });
  const response = await customerGet<ApiQuoteList>(
    `/api/v1/customer/quotes?${params.toString()}`,
  );
  return {
    items: response.items.map(mapQuote),
    total: response.total,
  };
}

export async function getQuote(id: string): Promise<Quote> {
  return mapQuote(
    await customerGet<ApiQuote>(
      `/api/v1/customer/quotes/${encodeURIComponent(id)}`,
    ),
  );
}
