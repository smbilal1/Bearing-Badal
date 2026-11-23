// Synthetic UI view models, not a backend API contract. No stock counts.
export type Option = {
  id: string;
  type: string;
  brand: string;
  supplier: string;
  city?: string | null;
  brandId?: string;
  supplierId?: string;
};
export type Bearing = {
  id: string;
  number: string;
  description: string;
  options: Option[];
};
export type Quote = {
  id: string;
  reference: string;
  bearing: string;
  option: Option;
  quantity: number;
  createdAt: string;
  replyVia?: "email" | "whatsapp";
  replyTo?: string;
  isBackorder?: boolean;
};
export const bearings: Bearing[] = [
  {
    id: "6205",
    number: "6205",
    description: "Deep groove ball bearing · 25 × 52 × 15 mm",
    options: [
      {
        id: "6205-skf",
        type: "2RS · Rubber seals",
        brand: "SKF",
        supplier: "Demo Industrial Supply",
        city: "Karachi",
      },
      {
        id: "6205-nsk",
        type: "ZZ · Metal shields",
        brand: "NSK",
        supplier: "Demo Bearing Traders",
        city: "Lahore",
      },
      {
        id: "6205-ntn",
        type: "Open",
        brand: "NTN",
        supplier: "Demo Industrial Supply",
        city: "Karachi",
      },
    ],
  },
  {
    id: "6204",
    number: "6204",
    description: "Deep groove ball bearing · 20 × 47 × 14 mm",
    options: [
      {
        id: "6204-skf",
        type: "2RS · Rubber seals",
        brand: "SKF",
        supplier: "Demo Industrial Supply",
        city: "Karachi",
      },
      {
        id: "6204-nsk",
        type: "ZZ · Metal shields",
        brand: "NSK",
        supplier: "Demo Bearing Traders",
        city: "Lahore",
      },
    ],
  },
  {
    id: "6306",
    number: "6306",
    description: "Deep groove ball bearing · 30 × 72 × 19 mm",
    options: [
      {
        id: "6306-ntn",
        type: "ZZ · Metal shields",
        brand: "NTN",
        supplier: "Demo Bearing Traders",
        city: "Lahore",
      },
    ],
  },
  {
    id: "30205",
    number: "30205",
    description: "Tapered roller bearing · 25 × 52 × 16.25 mm",
    options: [
      {
        id: "30205-skf",
        type: "Tapered roller",
        brand: "SKF",
        supplier: "Demo Industrial Supply",
        city: "Karachi",
      },
    ],
  },
];
export const initialQuotes: Quote[] = [
  {
    id: "sample-1",
    reference: "DEMO-000103",
    bearing: "6204",
    option: bearings[1]!.options[0]!,
    quantity: 24,
    createdAt: "2026-10-10T07:00:00Z",
  },
  {
    id: "sample-2",
    reference: "DEMO-000102",
    bearing: "6306",
    option: bearings[2]!.options[0]!,
    quantity: 12,
    createdAt: "2026-10-09T06:30:00Z",
  },
  {
    id: "sample-3",
    reference: "DEMO-000101",
    bearing: "30205",
    option: bearings[3]!.options[0]!,
    quantity: 8,
    createdAt: "2026-10-08T05:00:00Z",
  },
];
export function demoAvailability(optionId: string): boolean {
  return optionId !== "6205-nsk" && optionId !== "6306-ntn";
}
export function validQuantity(value: string): number | null {
  if (!/^\d+$/.test(value.trim())) return null;
  const quantity = Number(value);
  return Number.isSafeInteger(quantity) && quantity >= 1 && quantity <= 100000
    ? quantity
    : null;
}
