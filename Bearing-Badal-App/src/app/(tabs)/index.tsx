import { useMemo, useState } from "react";
import { router } from "expo-router";
import { Pressable, StyleSheet, TextInput, View } from "react-native";
import { Screen } from "@/components/screen";
import { BrandLogo } from "@/components/brand-logo";
import { Icon } from "@/components/icon";
import { Typography } from "@/components/typography";
import { CatalogueFilters, emptyCatalogueFilters } from "@/components/catalogue-filters";
import { bearings } from "@/features/demo/fixtures";
import { theme } from "@/theme/tokens";

const normalize = (value: string) => value.replace(/[^a-z0-9]/gi, "").toLowerCase();
const familyOf = (description: string) => description.split(" · ")[0] ?? description;
const brands = [...new Set(bearings.flatMap((bearing) => bearing.options.map((option) => option.brand)))].sort();
const families = [...new Set(bearings.map((bearing) => familyOf(bearing.description)))].sort();

export default function SearchScreen() {
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState(emptyCatalogueFilters);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const filterCount = Number(Boolean(filters.brand)) + Number(Boolean(filters.family));
  const results = useMemo(() => {
    const term = normalize(query.trim());
    return bearings.flatMap((bearing) => {
      if (filters.family && familyOf(bearing.description) !== filters.family) return [];
      const options = bearing.options.filter((option) => !filters.brand || option.brand === filters.brand);
      if (!options.length) return [];
      const matches = !term || normalize(`${bearing.number} ${bearing.description}`).includes(term) || options.some((option) => normalize(`${option.brand} ${option.supplier} ${option.type}`).includes(term));
      return matches ? [{ ...bearing, options }] : [];
    });
  }, [query, filters]);

  return (
    <Screen>
      <View style={styles.header}>
        <BrandLogo />
        <Pressable accessibilityRole="button" accessibilityLabel="Open account" onPress={() => router.push("/account")} style={styles.accountShortcut}>
          <Icon name="account" size={22} />
        </Pressable>
      </View>
      <View style={styles.intro}>
        <Typography variant="title" style={styles.title}>Find your bearing.</Typography>
        <Typography variant="caption">The right fit. For whatever comes next.</Typography>
      </View>
      <View style={styles.searchRow}>
        <View style={styles.searchBox}>
          <Icon name="search" size={19} color={theme.colors.muted} />
          <TextInput accessibilityLabel="Search bearings" placeholder="Search number or brand" placeholderTextColor={theme.colors.muted} value={query} onChangeText={setQuery} autoCorrect={false} returnKeyType="search" style={styles.searchInput} />
          {query.length > 0 && (
            <Pressable accessibilityRole="button" accessibilityLabel="Clear search" onPress={() => setQuery("")} style={styles.clearSearch}>
              <Icon name="close" size={16} color={theme.colors.muted} />
            </Pressable>
          )}
        </View>
        <Pressable accessibilityRole="button" accessibilityLabel="Open filters" accessibilityState={{ expanded: filtersOpen }} onPress={() => setFiltersOpen(true)} style={styles.filterButton}>
          <Icon name="filters" size={21} color={theme.colors.surface} />
          {filterCount > 0 && <View style={styles.filterCount}><Typography style={styles.filterCountText}>{filterCount}</Typography></View>}
        </Pressable>
      </View>
      {filterCount > 0 && (
        <View style={styles.appliedFilters}>
          <Typography style={styles.filterSummary}>{[filters.brand, filters.family].filter(Boolean).join(" · ")}</Typography>
          <Pressable accessibilityRole="button" accessibilityLabel="Clear all filters" onPress={() => setFilters(emptyCatalogueFilters)} style={styles.clearFilters}><Typography style={styles.clearFiltersText}>Clear</Typography></Pressable>
        </View>
      )}
      <View style={styles.sectionHeading}>
        <Typography variant="heading" style={styles.sectionTitle}>Browse bearings</Typography>
        <Typography style={styles.resultCount}>{results.length} {results.length === 1 ? "result" : "results"}</Typography>
      </View>
      <View style={styles.list}>
        {results.map((bearing) => (
          <Pressable key={bearing.id} accessibilityRole="button" accessibilityLabel={`View bearing ${bearing.number}`} onPress={() => router.push({ pathname: "/bearing/[id]", params: { id: bearing.id } })} style={({ pressed }) => [styles.productCard, pressed && styles.pressed]}>
            <View style={styles.productInfo}>
              <View style={styles.productHeading}>
                <Typography variant="heading" style={styles.productNumber}>{bearing.number}</Typography>
                <Icon name="arrow-right" size={21} color={theme.colors.ink} />
              </View>
              <Typography style={styles.description}>{familyOf(bearing.description)}</Typography>
              <Typography style={styles.dimensions}>{bearing.description.split(" · ")[1]}</Typography>
            </View>
            <View style={styles.cardFooter}>
              <Typography style={styles.brandLine}>{[...new Set(bearing.options.map((option) => option.brand))].join("   /   ")}</Typography>
              <Typography style={styles.optionCount}>{bearing.options.length} {filterCount ? "matching " : ""}{bearing.options.length === 1 ? "option" : "options"}</Typography>
            </View>
          </Pressable>
        ))}
      </View>
      {!results.length && (
        <View style={styles.emptyState}>
          <Icon name="search" size={28} color={theme.colors.accent} />
          <Typography variant="heading">No matching bearings</Typography>
          <Typography variant="caption" style={styles.emptyCopy}>Try another number or adjust your filters.</Typography>
          <Pressable accessibilityRole="button" onPress={() => { setQuery(""); setFilters(emptyCatalogueFilters); }} style={styles.resetSearch}>
            <Typography style={styles.clearFiltersText}>Reset search</Typography>
          </Pressable>
        </View>
      )}
      {filtersOpen && <CatalogueFilters value={filters} brands={brands} families={families} onClose={() => setFiltersOpen(false)} onApply={(value) => { setFilters(value); setFiltersOpen(false); }} />}
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  accountShortcut: { width: 44, height: 44, borderRadius: 22, backgroundColor: theme.colors.surface, alignItems: "center", justifyContent: "center" },
  intro: { gap: 6, marginTop: 5 },
  title: { fontSize: 30, lineHeight: 37, letterSpacing: -1 },
  searchRow: { flexDirection: "row", gap: 9 },
  searchBox: { flex: 1, minWidth: 0, minHeight: 54, paddingLeft: 15, paddingRight: 6, flexDirection: "row", alignItems: "center", gap: 9, backgroundColor: theme.colors.surface, borderRadius: 17 },
  searchInput: { flex: 1, minWidth: 0, minHeight: 54, padding: 0, fontSize: 13, fontFamily: theme.fonts.regular, color: theme.colors.ink },
  clearSearch: { width: 32, minHeight: 44, alignItems: "center", justifyContent: "center" },
  filterButton: { width: 54, height: 54, borderRadius: 17, backgroundColor: theme.colors.primary, alignItems: "center", justifyContent: "center" },
  filterCount: { position: "absolute", right: -3, top: -4, width: 19, height: 19, borderRadius: 10, backgroundColor: theme.colors.ink, alignItems: "center", justifyContent: "center" },
  filterCountText: { color: theme.colors.surface, fontFamily: theme.fonts.semibold, fontSize: 10 },
  appliedFilters: { flexDirection: "row", alignItems: "center", gap: 12, marginTop: -15, marginBottom: -12 },
  filterSummary: { flex: 1, fontSize: 12, color: theme.colors.muted, lineHeight: 18 },
  clearFilters: { minHeight: 44, justifyContent: "center", paddingHorizontal: 6 },
  clearFiltersText: { fontFamily: theme.fonts.semibold, color: theme.colors.primary, fontSize: 12 },
  sectionHeading: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 10, marginTop: 4 },
  sectionTitle: { fontSize: 18, lineHeight: 25 },
  resultCount: { color: theme.colors.muted, fontSize: 12 },
  list: { gap: 16 },
  productCard: { backgroundColor: theme.colors.surface, borderRadius: theme.radius.lg, overflow: "hidden" },
  pressed: { opacity: 0.8 },
  productInfo: { paddingHorizontal: 21, paddingTop: 20, paddingBottom: 18, gap: 6 },
  productHeading: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 3 },
  productNumber: { fontFamily: theme.fonts.bold, fontSize: 29, lineHeight: 35, letterSpacing: -0.9 },
  description: { fontFamily: theme.fonts.medium, color: theme.colors.ink, fontSize: 13, lineHeight: 19 },
  dimensions: { color: theme.colors.muted, fontSize: 12, lineHeight: 19 },
  cardFooter: { paddingHorizontal: 21, paddingVertical: 13, backgroundColor: theme.colors.cardFooter, flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 8 },
  brandLine: { color: theme.colors.primary, fontSize: 11, fontFamily: theme.fonts.bold, letterSpacing: 0.4 },
  optionCount: { color: theme.colors.accent, fontSize: 11, fontFamily: theme.fonts.medium },
  emptyState: { minHeight: 190, justifyContent: "center", alignItems: "center", gap: 10, backgroundColor: theme.colors.surface, borderRadius: theme.radius.lg, padding: 22 },
  emptyCopy: { textAlign: "center" },
  resetSearch: { minHeight: 44, justifyContent: "center" },
});
