import { useState } from "react";
import { KeyboardAvoidingView, Modal, Platform, Pressable, ScrollView, StyleSheet, View, useWindowDimensions } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Button } from "./button";
import { Field } from "./field";
import { Icon } from "./icon";
import { Typography } from "./typography";
import { theme } from "@/theme/tokens";

export type RequestFiltersValue = { brand: string | null; type: string | null; minimum: string; maximum: string };
export const emptyRequestFilters: RequestFiltersValue = { brand: null, type: null, minimum: "", maximum: "" };

export function RequestFilters({ value, brands, types, onClose, onApply }: {
  value: RequestFiltersValue; brands: string[]; types: string[];
  onClose: () => void; onApply: (value: RequestFiltersValue) => void;
}) {
  const [draft, setDraft] = useState(value);
  const [error, setError] = useState("");
  const { height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  function apply() {
    const minimum = draft.minimum.trim();
    const maximum = draft.maximum.trim();
    if ([minimum, maximum].some((entry) => entry !== "" && (!/^\d+$/.test(entry) || !Number.isSafeInteger(Number(entry)) || Number(entry) < 1))) {
      setError("Enter positive whole numbers for the quantity range."); return;
    }
    if (minimum && maximum && Number(minimum) > Number(maximum)) {
      setError("Minimum quantity cannot exceed maximum quantity."); return;
    }
    onApply({ ...draft, minimum, maximum });
  }
  return (
    <Modal visible transparent animationType="slide" onRequestClose={onClose}>
      <KeyboardAvoidingView style={styles.overlay} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <Pressable accessibilityRole="button" accessibilityLabel="Dismiss history filters" style={StyleSheet.absoluteFill} onPress={onClose} />
        <View accessibilityViewIsModal style={[styles.sheet, { maxHeight: height - insets.top - 24, paddingBottom: Math.max(16, insets.bottom) }]}>
          <View style={styles.header}>
            <Typography variant="heading" style={styles.heading}>Filter your requests</Typography>
            <Pressable accessibilityRole="button" accessibilityLabel="Close history filters" style={styles.close} onPress={onClose}><Icon name="close" size={20} /></Pressable>
          </View>
          <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={styles.content}>
            {([{ key: "brand", label: "Brand", values: brands }, { key: "type", label: "Bearing type", values: types }] as const).map((group) => (
              <View key={group.key} style={styles.group}>
                <Typography style={styles.label}>{group.label}</Typography>
                <View accessibilityRole="radiogroup" accessibilityLabel={group.label} style={styles.choices}>
                  {[null, ...group.values].map((item) => (
                    <Pressable key={item ?? "all"} accessibilityRole="radio" accessibilityLabel={item ?? `All ${group.key === "brand" ? "brands" : "types"}`} aria-checked={draft[group.key] === item} accessibilityState={{ checked: draft[group.key] === item }} onPress={() => setDraft((current) => ({ ...current, [group.key]: item }))} style={[styles.choice, draft[group.key] === item && styles.selected]}>
                      <Typography style={[styles.choiceText, draft[group.key] === item && styles.selectedText]}>{item ?? "All"}</Typography>
                    </Pressable>
                  ))}
                </View>
              </View>
            ))}
            <View style={styles.group}>
              <Typography style={styles.label}>Requested quantity</Typography>
              <View style={styles.range}>
                <View style={styles.rangeField}><Field label="Minimum quantity" placeholder="Any" keyboardType="number-pad" value={draft.minimum} onChangeText={(minimum) => { setDraft((current) => ({ ...current, minimum })); setError(""); }} /></View>
                <View style={styles.rangeField}><Field label="Maximum quantity" placeholder="Any" keyboardType="number-pad" value={draft.maximum} onChangeText={(maximum) => { setDraft((current) => ({ ...current, maximum })); setError(""); }} /></View>
              </View>
              {!!error && <Typography accessibilityRole="alert" style={styles.error}>{error}</Typography>}
            </View>
          </ScrollView>
          <View style={styles.actions}>
            <Pressable accessibilityRole="button" onPress={() => { setDraft(emptyRequestFilters); setError(""); }} style={styles.reset}><Typography style={styles.label}>Reset filters</Typography></Pressable>
            <View style={styles.apply}><Button title="Apply filters" onPress={apply} /></View>
          </View>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}
const styles = StyleSheet.create({
  overlay: { flex: 1, justifyContent: "flex-end", alignItems: "center", backgroundColor: "rgba(25,30,41,0.28)" },
  sheet: { width: "100%", maxWidth: 640, backgroundColor: theme.colors.surface, borderTopLeftRadius: 32, borderTopRightRadius: 32, paddingTop: 20 },
  header: { paddingHorizontal: 24, flexDirection: "row", alignItems: "center", gap: 10 },
  heading: { flex: 1 },
  close: { width: 44, height: 44, justifyContent: "center", alignItems: "center", backgroundColor: theme.colors.input, borderRadius: 22 },
  content: { padding: 24, gap: 24 },
  group: { gap: 12 },
  label: { fontFamily: theme.fonts.semibold, fontSize: 13 },
  choices: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  choice: { minHeight: 44, borderRadius: 13, backgroundColor: theme.colors.input, padding: 13 },
  selected: { backgroundColor: theme.colors.ink },
  choiceText: { fontSize: 12 },
  selectedText: { color: theme.colors.surface },
  range: { flexDirection: "row", gap: 12 },
  rangeField: { flex: 1 },
  error: { color: "#B42318", fontSize: 12 },
  actions: { paddingHorizontal: 24, paddingTop: 10, flexDirection: "row", gap: 12, alignItems: "center" },
  reset: { flex: 1, minHeight: 52, justifyContent: "center", alignItems: "center" },
  apply: { flex: 1.5 },
});
