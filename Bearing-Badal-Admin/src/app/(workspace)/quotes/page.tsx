import { Quotes } from "@/features/quotes";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  return (
    <Quotes
      initialStatus={typeof params.status === "string" ? params.status : ""}
      initialOpen={typeof params.open === "string" ? params.open : ""}
    />
  );
}
