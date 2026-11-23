import { notFound } from "next/navigation";
import { Catalogue, type Resource } from "@/features/catalog";
export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ resource: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { resource } = await params;
  const search = await searchParams;
  if (!["bearings", "options", "brands", "suppliers"].includes(resource))
    notFound();
  return (
    <Catalogue
      key={resource}
      resource={resource as Resource}
      initialBearing={
        typeof search.bearing_id === "string" ? search.bearing_id : ""
      }
    />
  );
}
