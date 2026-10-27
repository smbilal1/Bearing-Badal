import { useRef, useState } from "react";
import { router, useLocalSearchParams } from "expo-router";
import {
  Image,
  Pressable,
  StyleSheet,
  View,
} from "react-native";
import { Button } from "@/components/button";
import { Field } from "@/components/field";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { Icon } from "@/components/icon";
import {
  bearings,
  demoAvailability,
  validQuantity,
} from "@/features/demo/fixtures";
import { useDemo } from "@/features/demo/provider";
import { goBack } from "@/navigation/back";
import { theme } from "@/theme/tokens";

export default function BearingScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const bearing = bearings.find((item) => item.id === id);
  const { createQuote } = useDemo();
  const [optionId, setOptionId] = useState("");
  const [quantity, setQuantity] = useState("");
  const [available, setAvailable] = useState<boolean | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  const intent = useRef<string | null>(null);
  const option = bearing?.options.find((item) => item.id === optionId);

  function clearCheck() {
    setAvailable(null);
    setError("");
    intent.current = null;
  }

  if (!bearing) {
    return (
      <Screen>
        <Pressable accessibilityRole="button" onPress={() => goBack("/")} style={styles.backButton}>
          <Icon name="arrow-left" size={20} />
          <Typography style={styles.backText}>Catalogue</Typography>
        </Pressable>
        <Typography variant="title">Bearing not found</Typography>
        <Typography variant="caption">This item may have been removed from the catalogue.</Typography>
        <Button title="Back to catalogue" onPress={() => goBack("/")} />
      </Screen>
    );
  }

  return (
    <Screen>
      <Pressable accessibilityRole="button" accessibilityLabel="Back to catalogue" onPress={() => goBack("/")} style={styles.backButton}>
        <View style={styles.backCircle}><Icon name="arrow-left" size={20} /></View>
        <Typography style={styles.backText}>Catalogue</Typography>
      </Pressable>

      <View style={styles.hero}>
        <View style={styles.heroCaption}>
          <Typography style={styles.heroEyebrow}>BEARING SERIES</Typography>
          <Typography style={styles.heroNumber}>{bearing.number}</Typography>
          <Typography style={styles.heroDescription}>{bearing.description}</Typography>
        </View>
        <Image source={require("../../../assets/bearing-silver.png")} resizeMode="contain" style={styles.heroImage} />
        <View style={styles.heroMark}><View style={styles.heroMarkInner} /></View>
      </View>

      <View style={styles.sectionTitle}>
        <View style={styles.step}><Typography style={styles.stepText}>01</Typography></View>
        <View style={styles.sectionCopy}>
          <Typography variant="heading" style={styles.heading}>Choose an option</Typography>
          <Typography variant="caption">Compare brand and bearing configuration.</Typography>
        </View>
      </View>

      <View style={styles.options}>
        {bearing.options.map((item) => {
          const selected = optionId === item.id;
          return (
            <Pressable
              key={item.id}
              accessibilityRole="radio"
              accessibilityLabel={`${item.brand}, ${item.type}, ${item.supplier}`}
              accessibilityState={{ checked: selected, disabled: busy }}
              disabled={busy}
              onPress={() => { setOptionId(item.id); clearCheck(); }}
              style={({ pressed }) => [styles.option, selected && styles.selectedOption, pressed && styles.optionPressed]}
            >
              <View style={styles.optionTop}>
                <View style={[styles.brandTile, selected && styles.selectedBrandTile]}>
                  <Typography style={[styles.brandInitial, selected && styles.selectedBrandInitial]}>{item.brand.slice(0, 1)}</Typography>
                </View>
                <View style={styles.optionName}>
                  <Typography style={styles.brandName}>{item.brand}</Typography>
                  <Typography variant="caption" style={styles.optionType}>{item.type}</Typography>
                </View>
                <View style={[styles.radio, selected && styles.radioSelected]}>
                  {selected && <View style={styles.radioDot} />}
                </View>
              </View>
              <View style={styles.supplierRow}>
                <Typography style={styles.supplierLabel}>SUPPLIER</Typography>
                <Typography style={styles.supplierName}>{item.supplier}</Typography>
              </View>
            </Pressable>
          );
        })}
      </View>

      <View style={styles.sectionTitle}>
        <View style={styles.step}><Typography style={styles.stepText}>02</Typography></View>
        <View style={styles.sectionCopy}>
          <Typography variant="heading" style={styles.heading}>Your requirement</Typography>
          <Typography variant="caption">Enter the quantity you need.</Typography>
        </View>
      </View>
      <Field
        label="Required quantity"
        placeholder="e.g. 24"
        keyboardType="number-pad"
        value={quantity}
        editable={!busy}
        onChangeText={(value) => { setQuantity(value); clearCheck(); }}
        error={error}
      />
      <Button
        title="Check availability"
        disabled={!option || busy}
        onPress={() => {
          if (!option) return;
          if (validQuantity(quantity) === null) {
            setError("Enter a whole number between 1 and 100,000.");
            return;
          }
          setError("");
          setAvailable(demoAvailability(option.id));
        }}
      />
      {available !== null && (
        <View style={[styles.availability, available ? styles.available : styles.unavailable]}>
          <View style={styles.availabilityTop}>
            <View style={[styles.availabilityMark, available ? styles.markAvailable : styles.markUnavailable]}>
              <Typography style={styles.availabilityGlyph}>{available ? "✓" : "–"}</Typography>
            </View>
            <View style={styles.availabilityCopy}>
              <Typography variant="heading" style={styles.availabilityTitle}>{available ? "Available" : "Not available in that quantity"}</Typography>
              <Typography variant="caption" style={styles.availabilityBody}>
                {available ? "You can continue to request a quote for this option." : "Try a different option or contact the supplier."}
              </Typography>
            </View>
          </View>
          {available && (
            <Button
              title="Request a quote"
              busy={busy}
              onPress={() => {
                const count = validQuantity(quantity);
                if (!option || count === null || busyRef.current) return;
                busyRef.current = true;
                setBusy(true);
                intent.current ??= `${option.id}-${Date.now()}`;
                const quote = createQuote(bearing, option, count, intent.current);
                router.replace({ pathname: "/request/[id]", params: { id: quote.id, created: "true" } });
              }}
            />
          )}
        </View>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  backButton: { minHeight: 42, flexDirection: "row", alignItems: "center", alignSelf: "flex-start", gap: 10 },
  backCircle: { width: 34, height: 34, alignItems: "center", justifyContent: "center", borderRadius: 17, backgroundColor: theme.colors.surface, borderWidth: 1, borderColor: theme.colors.border },
  backText: { color: theme.colors.ink, fontSize: 14, fontWeight: "600" },
  hero: { minHeight: 220, borderRadius: 22, backgroundColor: theme.colors.primarySoft, overflow: "hidden", justifyContent: "center", paddingHorizontal: 22, borderWidth: 1, borderColor: "#E1E7F6" },
  heroCaption: { zIndex: 1, maxWidth: "57%", gap: 6 },
  heroEyebrow: { color: theme.colors.primary, fontSize: 10, fontWeight: "700", letterSpacing: 1.25 },
  heroNumber: { color: theme.colors.ink, fontSize: 39, lineHeight: 45, fontWeight: "700", letterSpacing: -1.5 },
  heroDescription: { color: theme.colors.muted, fontSize: 12, lineHeight: 18 },
  heroImage: { position: "absolute", width: 245, height: 245, right: -58, top: -8 },
  heroMark: { position: "absolute", width: 44, height: 44, borderRadius: 22, right: 19, bottom: 17, backgroundColor: "rgba(255,255,255,0.8)", alignItems: "center", justifyContent: "center" },
  heroMarkInner: { width: 18, height: 18, borderWidth: 2, borderColor: theme.colors.primary, borderRadius: 9 },
  sectionTitle: { flexDirection: "row", alignItems: "center", gap: 12, marginTop: 3 },
  step: { width: 36, height: 36, borderRadius: 12, backgroundColor: theme.colors.primary, alignItems: "center", justifyContent: "center" },
  stepText: { color: "#fff", fontSize: 12, fontWeight: "700", letterSpacing: 0.4 },
  sectionCopy: { flex: 1, gap: 1 },
  heading: { fontSize: 18, lineHeight: 24 },
  options: { gap: 10 },
  option: { position: "relative", overflow: "hidden", backgroundColor: theme.colors.surface, borderWidth: 1, borderColor: theme.colors.border, borderRadius: 17, padding: 14, gap: 11 },
  selectedOption: { borderColor: theme.colors.primary, backgroundColor: "#F8FAFF" },
  optionPressed: { opacity: 0.85 },
  optionTop: { flexDirection: "row", alignItems: "center", gap: 12 },
  brandTile: { width: 44, height: 44, borderRadius: 14, backgroundColor: theme.colors.accentSoft, alignItems: "center", justifyContent: "center" },
  selectedBrandTile: { backgroundColor: theme.colors.primary },
  brandInitial: { color: theme.colors.accent, fontSize: 19, fontWeight: "700" },
  selectedBrandInitial: { color: "#fff" },
  optionName: { flex: 1, gap: 1 },
  brandName: { color: theme.colors.ink, fontSize: 16, fontWeight: "700" },
  optionType: { fontSize: 13 },
  radio: { width: 21, height: 21, borderRadius: 11, borderWidth: 1.5, borderColor: "#B9C1CF", alignItems: "center", justifyContent: "center" },
  radioSelected: { borderColor: theme.colors.primary },
  radioDot: { width: 11, height: 11, borderRadius: 6, backgroundColor: theme.colors.primary },
  supplierRow: { borderTopWidth: 1, borderTopColor: theme.colors.border, paddingTop: 9, flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  supplierLabel: { color: theme.colors.muted, fontSize: 9, letterSpacing: 0.9, fontWeight: "700" },
  supplierName: { color: theme.colors.ink, fontSize: 11, fontWeight: "500", flexShrink: 1, textAlign: "right" },
  availability: { padding: 15, borderRadius: 17, borderWidth: 1, gap: 14 },
  available: { backgroundColor: "#F1F7F3", borderColor: "#D9E9DE" },
  unavailable: { backgroundColor: theme.colors.accentSoft, borderColor: theme.colors.border },
  availabilityTop: { flexDirection: "row", alignItems: "flex-start", gap: 11 },
  availabilityMark: { width: 30, height: 30, borderRadius: 15, alignItems: "center", justifyContent: "center" },
  markAvailable: { backgroundColor: "#DDEEE2" },
  markUnavailable: { backgroundColor: "#E3E7ED" },
  availabilityGlyph: { color: theme.colors.ink, fontSize: 17, fontWeight: "700" },
  availabilityCopy: { flex: 1, gap: 2 },
  availabilityTitle: { color: theme.colors.ink, fontSize: 15, fontWeight: "700" },
  availabilityBody: { fontSize: 12, lineHeight: 18 },
});
