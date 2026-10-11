import { router, useLocalSearchParams } from "expo-router";
import { Button } from "@/components/button";
import { Card } from "@/components/card";
import { Screen } from "@/components/screen";
import { Status } from "@/components/status";
import { Typography } from "@/components/typography";
import { useDemo } from "@/features/demo/provider";
export default function RequestScreen() {
  const { id, created } = useLocalSearchParams<{
    id: string;
    created?: string;
  }>();
  const { quotes } = useDemo();
  const quote = quotes.find((q) => q.id === id);
  if (!quote)
    return (
      <Screen>
        <Typography variant="title">Request not found</Typography>
        <Typography variant="caption">
          Demo requests reset when you reload or sign out.
        </Typography>
        <Button
          title="My Requests"
          onPress={() => router.replace("/requests")}
        />
      </Screen>
    );
  return (
    <Screen>
      <Typography variant="eyebrow">
        {created === "true" ? "DEMO REQUEST CREATED" : "REQUEST DETAILS"}
      </Typography>
      <Typography variant="title">
        {created === "true" ? "Your request is ready." : quote.reference}
      </Typography>
      {created === "true" && (
        <Typography variant="caption">
          This sample request was added to your demo history. No email was sent.
        </Typography>
      )}
      <Card>
        <Typography variant="eyebrow">REFERENCE</Typography>
        <Typography variant="heading">{quote.reference}</Typography>
        <Status value={quote.status} />
        <Typography variant="heading">
          {quote.bearing} · {quote.option.brand}
        </Typography>
        <Typography>{quote.option.type}</Typography>
        <Typography variant="caption">
          Supplier: {quote.option.supplier}
        </Typography>
        <Typography>Requested quantity: {quote.quantity}</Typography>
        <Typography variant="caption">
          {new Date(quote.createdAt).toLocaleString("en-GB", {
            timeZone: "Asia/Karachi",
          })}{" "}
          · Asia/Karachi
        </Typography>
      </Card>
      <Card>
        <Typography variant="heading">What happens next?</Typography>
        <Typography variant="caption">
          In the live app, the business and supplier receive your request. The
          business updates its status as your quote progresses.
        </Typography>
        <Typography variant="caption">
          Pricing and the final sale are handled directly with the business.
        </Typography>
      </Card>
      <Button
        title="View My Requests"
        onPress={() => router.replace("/requests")}
      />
      <Button
        title="Find another bearing"
        secondary
        onPress={() => router.replace("/")}
      />
    </Screen>
  );
}
