import { router, useFocusEffect, useLocalSearchParams } from "expo-router";
import { useCallback, useState } from "react";
import { ActivityIndicator } from "react-native";
import { Button } from "@/components/button";
import { Card } from "@/components/card";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { getQuote, type Quote } from "@/features/customer/api";
import { goBack } from "@/navigation/back";
import { theme } from "@/theme/tokens";

export default function RequestScreen() {
  const { id, created } = useLocalSearchParams<{
    id: string;
    created?: string;
  }>();
  const [quote, setQuote] = useState<Quote | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useFocusEffect(
    useCallback(() => {
      if (!id) {
        setLoading(false);
        return;
      }
      let active = true;
      setLoading(true);
      setError("");
      void getQuote(id)
        .then((item) => {
          if (active) setQuote(item);
        })
        .catch((caught) => {
          if (active) {
            setError(
              caught instanceof Error ? caught.message : "Could not load this request.",
            );
          }
        })
        .finally(() => {
          if (active) setLoading(false);
        });
      return () => {
        active = false;
      };
    }, [id]),
  );

  if (loading) {
    return (
      <Screen>
        <ActivityIndicator color={theme.colors.primary} />
      </Screen>
    );
  }

  if (!quote) {
    return (
      <Screen>
        <Typography variant="title">Request not found</Typography>
        <Typography variant="caption">
          {error || "Return to your requests to choose another reference."}
        </Typography>
        <Button title="My Requests" onPress={() => router.dismissTo("/requests")} />
      </Screen>
    );
  }

  return (
    <Screen>
      {created !== "true" && (
        <Button
          title="Back to requests"
          secondary
          icon="arrow-left"
          onPress={() => goBack("/requests")}
        />
      )}
      <Typography variant="eyebrow">
        {created === "true" ? "REQUEST CREATED" : "REQUEST DETAILS"}
      </Typography>
      <Typography variant="title">
        {created === "true" ? "Your request is ready." : quote.reference}
      </Typography>
      {created === "true" && (
        <Typography variant="caption">
          You can find this reference in My Requests.
        </Typography>
      )}
      <Card>
        <Typography variant="eyebrow">REFERENCE</Typography>
        <Typography variant="heading">{quote.reference}</Typography>
        <Typography variant="heading">
          {quote.bearing} · {quote.brand}
        </Typography>
        <Typography>{quote.type}</Typography>
        <Typography>Requested quantity: {quote.quantity}</Typography>
        {!!quote.replyVia && (
          <Typography>
            Reply via: {quote.replyVia === "email" ? "Email" : "WhatsApp"}
            {quote.replyTo ? ` · ${quote.replyTo}` : ""}
          </Typography>
        )}
        {quote.isBackorder && <Typography>Ordered on request</Typography>}
        {!!quote.note && <Typography variant="caption">Note: {quote.note}</Typography>}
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
          Keep this reference for any enquiries about your requirement.
        </Typography>
        <Typography variant="caption">
          Pricing and the final sale are handled directly with the business.
        </Typography>
      </Card>
      <Button
        title="View My Requests"
        onPress={() => router.dismissTo("/requests")}
      />
      <Button
        title="Find another bearing"
        secondary
        onPress={() => router.dismissTo("/")}
      />
    </Screen>
  );
}
