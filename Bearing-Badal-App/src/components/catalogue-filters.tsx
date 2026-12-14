import { useState } from "react";
import { Modal, Pressable, ScrollView, StyleSheet, View, useWindowDimensions } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Button } from "./button";
import { Icon } from "./icon";
import { Typography } from "./typography";
import type { Brand } from "@/features/customer/api";
import { theme } from "@/theme/tokens";

export type CatalogueFilterValue = { brand: Brand | null; city: string | null };
export const emptyCatalogueFilters: CatalogueFilterValue = { brand: null, city: null };

export function CatalogueFilters({
  value,
  brands,
  cities,
  onApply,
  onClose,
}: {
  value: CatalogueFilterValue;
  brands: Brand[];
  cities: string[];
  onApply: (value: CatalogueFilterValue) => void;
  onClose: () => void;
}) {
  const [draft, setDraft] = useState(value);
  const { height } = useWindowDimensions();
  const insets = useSafeAreaInsets();

  return (
    <Modal visible transparent animationType="slide" onRequestClose={onClose} statusBarTranslucent>
      <View style={styles.overlay}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Dismiss filters"
          style={StyleSheet.absoluteFill}
          onPress={onClose}
        />
        <View
          accessibilityViewIsModal
          style={[
            styles.sheet,
            { maxHeight: height - insets.top - 24, paddingBottom: Math.max(insets.bottom, 16) },
          ]}
        >
          <View style={styles.handle} />
          <View style={styles.header}>
            <View style={styles.headerCopy}>
              <Typography variant="heading">Filter results</Typography>
              <Typography variant="caption">Choose from matches for your search.</Typography>
            </View>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Close filters"
              onPress={onClose}
              style={styles.close}
            >
              <Icon name="close" size={20} />
            </Pressable>
          </View>
          <ScrollView contentContainerStyle={styles.content}>
            <View style={styles.group}>
              <Typography style={styles.label}>Company</Typography>
              <View accessibilityRole="radiogroup" accessibilityLabel="Company" style={styles.options}>
                {[null, ...brands].map((item) => {
                  const selected = item ? draft.brand?.id === item.id : draft.brand === null;
                  return (
                    <Pressable
                      key={item?.id ?? "all"}
                      accessibilityRole="radio"
                      accessibilityLabel={item?.name ?? "All companies"}
                      accessibilityState={{ checked: selected }}
                      onPress={() => setDraft((current) => ({ ...current, brand: item }))}
                      style={[styles.choice, selected && styles.selected]}
                    >
                      <Typography style={[styles.choiceText, selected && styles.selectedText]}>
                        {item?.name ?? "All"}
                      </Typography>
                    </Pressable>
                  );
                })}
              </View>
            </View>
            <View style={styles.group}>
              <Typography style={styles.label}>City</Typography>
              {cities.length === 0 && !draft.city ? (
                <Typography variant="caption">No cities listed for these matches.</Typography>
              ) : (
                <View accessibilityRole="radiogroup" accessibilityLabel="City" style={styles.options}>
                  {[null, ...cities].map((item) => {
                    const selected = draft.city === item;
                    return (
                      <Pressable
                        key={item ?? "all"}
                        accessibilityRole="radio"
                        accessibilityLabel={item ?? "All cities"}
                        accessibilityState={{ checked: selected }}
                        onPress={() => setDraft((current) => ({ ...current, city: item }))}
                        style={[styles.choice, selected && styles.selected]}
                      >
                        <Typography style={[styles.choiceText, selected && styles.selectedText]}>
                          {item ?? "All"}
                        </Typography>
                      </Pressable>
                    );
                  })}
                </View>
              )}
            </View>
          </ScrollView>
          <View style={styles.actions}>
            <Pressable
              accessibilityRole="button"
              onPress={() => setDraft(emptyCatalogueFilters)}
              style={styles.reset}
            >
              <Typography style={styles.resetText}>Reset filters</Typography>
            </Pressable>
            <View style={styles.apply}>
              <Button title="Apply filters" onPress={() => onApply(draft)} icon="arrow-right" />
            </View>
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: { flex: 1, backgroundColor: "rgba(25,30,41,0.28)", justifyContent: "flex-end", alignItems: "center" },
  sheet: { width: "100%", maxWidth: 640, backgroundColor: theme.colors.surface, borderTopLeftRadius: theme.radius.dock, borderTopRightRadius: theme.radius.dock, paddingTop: 12 },
  handle: { alignSelf: "center", width: 36, height: 4, borderRadius: 2, backgroundColor: theme.colors.border, marginBottom: 16 },
  header: { flexDirection: "row", alignItems: "center", paddingHorizontal: 24, gap: 8 },
  headerCopy: { flex: 1, gap: 4 },
  close: { width: 44, height: 44, borderRadius: 22, backgroundColor: theme.colors.input, alignItems: "center", justifyContent: "center" },
  content: { padding: 24, gap: 25 },
  group: { gap: 12 },
  label: { fontFamily: theme.fonts.semibold, fontSize: 14 },
  options: { flexDirection: "row", flexWrap: "wrap", gap: 9 },
  choice: { minHeight: 44, borderRadius: 13, paddingHorizontal: 17, paddingVertical: 12, backgroundColor: theme.colors.input },
  selected: { backgroundColor: theme.colors.ink },
  choiceText: { fontFamily: theme.fonts.medium, fontSize: 13 },
  selectedText: { color: theme.colors.surface },
  actions: { flexDirection: "row", gap: 12, paddingHorizontal: 24, paddingTop: 10, alignItems: "center" },
  reset: { flex: 1, minHeight: 52, alignItems: "center", justifyContent: "center" },
  resetText: { fontFamily: theme.fonts.medium, fontSize: 13 },
  apply: { flex: 1.5 },
});
