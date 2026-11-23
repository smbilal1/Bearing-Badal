import { Customers } from "@/features/customers";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  return (
    <Customers
      initialStatus={typeof params.status === "string" ? params.status : ""}
      initialOpen={typeof params.open === "string" ? params.open : ""}
    />
  );
}
