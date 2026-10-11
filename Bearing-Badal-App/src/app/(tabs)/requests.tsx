import { useState } from "react";
import { router } from "expo-router";
import { Pressable, StyleSheet, View } from "react-native";
import { Card } from "@/components/card";
import { Screen } from "@/components/screen";
import { Status } from "@/components/status";
import { Typography } from "@/components/typography";
import { useDemo } from "@/features/demo/provider";
import { theme } from "@/theme/tokens";
export default function RequestsScreen() {
  const { quotes } = useDemo();
  const [filter, setFilter] = useState("All");
  const visible = quotes.filter((q) => filter === "All" || q.status === filter);
  return (
    <Screen>
      <Typography variant="eyebrow">YOUR QUOTES</Typography>
      <Typography variant="title">My Requests</Typography>
      <Typography variant="caption">
        Every request. One place to follow its progress.
      </Typography>
      <View style={styles.filters}>
        {["All", "Requested", "Quoted", "Closed"].map((item) => (
          <Pressable
            key={item}
            accessibilityRole="button"
            accessibilityState={{ selected: filter === item }}
            onPress={() => setFilter(item)}
            style={[styles.filter, filter === item && styles.active]}
          >
            <Typography
              variant="caption"
              style={filter === item && { color: "#fff" }}
            >
              {item}
            </Typography>
          </Pressable>
        ))}
      </View>
      {visible.map((quote) => (
        <Pressable
          key={quote.id}
          accessibilityRole="button"
          accessibilityLabel={`Open request ${quote.reference}`}
          onPress={() =>
            router.push({ pathname: "/request/[id]", params: { id: quote.id } })
          }
        >
          <Card>
            <Typography variant="eyebrow">{quote.reference}</Typography>
            <Typography variant="heading">
              {quote.bearing} · {quote.option.brand}
            </Typography>
            <Typography variant="caption">
              {quote.option.type} · Requested quantity: {quote.quantity}
            </Typography>
            <Status value={quote.status} />
          </Card>
        </Pressable>
      ))}
      {!visible.length && (
        <Card>
          <Typography variant="heading">No requests in this status</Typography>
          <Typography variant="caption">
            Choose another filter or request a quote from Search.
          </Typography>
        </Card>
      )}
    </Screen>
  );
}
const styles = StyleSheet.create({
  filters: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  filter: {
    padding: 12,
    borderRadius: 10,
    backgroundColor: theme.colors.surface,
  },
  active: { backgroundColor: theme.colors.primary },
});
