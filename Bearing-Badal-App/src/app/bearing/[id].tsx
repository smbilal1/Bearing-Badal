import { useRef, useState } from "react";
import { router, useLocalSearchParams } from "expo-router";
import { Pressable, StyleSheet, View } from "react-native";
import { Button } from "@/components/button";
import { Card } from "@/components/card";
import { Field } from "@/components/field";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import {
  bearings,
  demoAvailability,
  validQuantity,
} from "@/features/demo/fixtures";
import { useDemo } from "@/features/demo/provider";
import { theme } from "@/theme/tokens";
export default function BearingScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const bearing = bearings.find((b) => b.id === id);
  const { createQuote } = useDemo();
  const [optionId, setOptionId] = useState("");
  const [quantity, setQuantity] = useState("");
  const [available, setAvailable] = useState<boolean | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  const intent = useRef<string | null>(null);
  const option = bearing?.options.find((o) => o.id === optionId);
  function clearCheck() {
    setAvailable(null);
    setError("");
    intent.current = null;
  }
  if (!bearing)
    return (
      <Screen>
        <Typography variant="title">Bearing not found</Typography>
        <Button title="Back to search" onPress={() => router.replace("/")} />
      </Screen>
    );
  return (
    <Screen>
      <Button
        title="Back to search"
        secondary
        onPress={() => router.replace("/")}
      />
      <Typography variant="eyebrow">BEARING DETAILS</Typography>
      <Typography variant="title">{bearing.number}</Typography>
      <Typography variant="caption">{bearing.description}</Typography>
      <Typography variant="heading">1. Choose your option</Typography>
      {bearing.options.map((item) => (
        <Pressable
          key={item.id}
          accessibilityRole="radio"
          accessibilityLabel={`${item.brand}, ${item.type}, ${item.supplier}`}
          accessibilityState={{ checked: optionId === item.id, disabled: busy }}
          disabled={busy}
          onPress={() => {
            setOptionId(item.id);
            clearCheck();
          }}
          style={[styles.option, optionId === item.id && styles.selected]}
        >
          <View style={styles.row}>
            <Typography variant="heading">{item.brand}</Typography>
            <Typography style={styles.selection}>
              {optionId === item.id ? "Selected" : "Select"}
            </Typography>
          </View>
          <Typography>{item.type}</Typography>
          <Typography variant="caption">{item.supplier}</Typography>
        </Pressable>
      ))}
      <Typography variant="heading">2. Check your quantity</Typography>
      <Field
        label="Required quantity"
        placeholder="e.g. 24"
        keyboardType="number-pad"
        value={quantity}
        editable={!busy}
        onChangeText={(value) => {
          setQuantity(value);
          clearCheck();
        }}
        error={error}
      />
      <Button
        title="Check availability"
        disabled={!option || busy}
        onPress={() => {
          if (!option) return;
          if (validQuantity(quantity) === null) {
            setError(
              "Enter a whole number between 1 and 100,000 for this demo.",
            );
            return;
          }
          setError("");
          setAvailable(demoAvailability(option.id));
        }}
      />
      {available !== null && (
        <Card>
          <Typography variant="heading">
            {available ? "Available" : "Not available in that quantity"}
          </Typography>
          <Typography variant="caption">
            {available
              ? "You can now request a quote for this option."
              : "Try another option, or contact the business for help."}
          </Typography>
          <Typography variant="caption">
            This is a simulated result, not a live stock check.
          </Typography>
          {available && (
            <Button
              title="Request a demo quote"
              busy={busy}
              onPress={() => {
                const count = validQuantity(quantity);
                if (!option || count === null || busyRef.current) return;
                busyRef.current = true;
                setBusy(true);
                intent.current ??= `${option.id}-${Date.now()}`;
                const quote = createQuote(
                  bearing,
                  option,
                  count,
                  intent.current,
                );
                router.replace({
                  pathname: "/request/[id]",
                  params: { id: quote.id, created: "true" },
                });
              }}
            />
          )}
        </Card>
      )}
    </Screen>
  );
}
const styles = StyleSheet.create({
  option: {
    padding: 20,
    backgroundColor: theme.colors.surface,
    borderRadius: 16,
    borderWidth: 2,
    borderColor: theme.colors.border,
    gap: 6,
  },
  selected: {
    borderColor: theme.colors.primary,
    backgroundColor: theme.colors.primarySoft,
  },
  row: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "space-between",
    gap: 8,
  },
  selection: { color: theme.colors.primary, fontSize: 14, fontWeight: "600" },
});
