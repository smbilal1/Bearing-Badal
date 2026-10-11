import { useState } from "react";
import { router } from "expo-router";
import { Pressable, StyleSheet, View } from "react-native";
import { Card } from "@/components/card";
import { Field } from "@/components/field";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { bearings } from "@/features/demo/fixtures";
import { theme } from "@/theme/tokens";
const normalize = (text: string) =>
  text.replace(/[^a-z0-9]/gi, "").toLowerCase();
export default function SearchScreen() {
  const [query, setQuery] = useState("");
  const [brand, setBrand] = useState("All brands");
  const [supplier, setSupplier] = useState("All suppliers");
  const suppliers = [
    "All suppliers",
    ...new Set(bearings.flatMap((b) => b.options.map((o) => o.supplier))),
  ];
  const results = bearings.filter((bearing) => {
    const options = bearing.options.filter(
      (o) =>
        (brand === "All brands" || o.brand === brand) &&
        (supplier === "All suppliers" || o.supplier === supplier),
    );
    return (
      options.length &&
      (!query.trim() ||
        normalize(bearing.number).includes(normalize(query)) ||
        options.some((o) =>
          normalize(`${o.brand} ${o.supplier} ${o.type}`).includes(
            normalize(query),
          ),
        ))
    );
  });
  return (
    <Screen>
      <Typography variant="eyebrow">BEARING BADAL</Typography>
      <Typography variant="title">Find your bearing.</Typography>
      <Typography variant="caption">
        Search the catalog. Choose your option. Request a quote.
      </Typography>
      <Field
        label="Search bearings"
        placeholder="Bearing number, brand or supplier"
        value={query}
        onChangeText={setQuery}
        autoCorrect={false}
        returnKeyType="search"
      />
      <View style={styles.chips}>
        {["All brands", "SKF", "NSK", "NTN"].map((item) => (
          <Pressable
            accessibilityRole="button"
            accessibilityState={{ selected: brand === item }}
            key={item}
            onPress={() => setBrand(item)}
            style={[styles.chip, brand === item && styles.active]}
          >
            <Typography
              variant="caption"
              style={brand === item && styles.activeText}
            >
              {item}
            </Typography>
          </Pressable>
        ))}
      </View>
      <View style={styles.chips}>
        {suppliers.map((item) => (
          <Pressable
            accessibilityRole="button"
            accessibilityState={{ selected: supplier === item }}
            key={item}
            onPress={() => setSupplier(item)}
            style={[styles.chip, supplier === item && styles.active]}
          >
            <Typography
              variant="caption"
              style={supplier === item && styles.activeText}
            >
              {item}
            </Typography>
          </Pressable>
        ))}
      </View>
      <Typography variant="caption">
        {results.length} bearing {results.length === 1 ? "family" : "families"}
      </Typography>
      {results.map((bearing) => (
        <Pressable
          key={bearing.id}
          accessibilityRole="button"
          accessibilityLabel={`View bearing ${bearing.number}`}
          onPress={() =>
            router.push({
              pathname: "/bearing/[id]",
              params: { id: bearing.id },
            })
          }
        >
          <Card>
            <View style={styles.row}>
              <Typography variant="heading">{bearing.number}</Typography>
              <Typography style={styles.arrow}>↗</Typography>
            </View>
            <Typography variant="caption">{bearing.description}</Typography>
            <Typography variant="caption">
              {[...new Set(bearing.options.map((o) => o.brand))].join(" / ")} ·{" "}
              {bearing.options.length} options
            </Typography>
          </Card>
        </Pressable>
      ))}
      {!results.length && (
        <Card>
          <Typography variant="heading">No matching bearings</Typography>
          <Typography variant="caption">
            Try a different number or clear the brand and supplier filters.
          </Typography>
        </Card>
      )}
    </Screen>
  );
}
const styles = StyleSheet.create({
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: {
    paddingHorizontal: 14,
    paddingVertical: 12,
    borderRadius: 12,
    backgroundColor: theme.colors.surface,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  active: {
    backgroundColor: theme.colors.primary,
    borderColor: theme.colors.primary,
  },
  activeText: { color: "#fff", fontWeight: "600" },
  row: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  arrow: { color: theme.colors.primary, fontSize: 24 },
});
