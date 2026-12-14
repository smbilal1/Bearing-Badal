import { useEffect, useRef, useState } from "react";
import { router } from "expo-router";
import { ActivityIndicator, Pressable, StyleSheet, TextInput, View } from "react-native";
import { Screen } from "@/components/screen";
import { BrandLogo } from "@/components/brand-logo";
import { Icon } from "@/components/icon";
import { Typography } from "@/components/typography";
import { CatalogueFilters, emptyCatalogueFilters } from "@/components/catalogue-filters";
import type { CatalogueFilterValue } from "@/components/catalogue-filters";
import {
  searchBearings,
  type BearingCard,
  type SearchFilters,
} from "@/features/customer/api";
import { ApiError } from "@/features/auth/api";
import { theme } from "@/theme/tokens";

const EMPTY_FACETS: SearchFilters = { brands: [], cities: [] };

export default function SearchScreen() {
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState<CatalogueFilterValue>(emptyCatalogueFilters);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [items, setItems] = useState<BearingCard[]>([]);
  const [facets, setFacets] = useState<SearchFilters>(EMPTY_FACETS);
  const [offset, setOffset] = useState(0);
  const [total, setTotal] = useState(0);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState("");
  const [error, setError] = useState("");
  const [loadedKey, setLoadedKey] = useState("");
  const [errorKey, setErrorKey] = useState("");
  const [retrying, setRetrying] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const generation = useRef(0);
  const lastSearchedTerm = useRef("");
  const term = query.trim();
  const brandId = filters.brand?.id;
  const city = filters.city ?? undefined;
  const requestKey = `${term}\0${brandId ?? ""}\0${city ?? ""}`;

  useEffect(() => {
    const current = ++generation.current;
    if (!term) {
      lastSearchedTerm.current = "";
      return;
    }
    const delay = term !== lastSearchedTerm.current ? 350 : 0;
    const timer = setTimeout(() => {
      lastSearchedTerm.current = term;
      setLoadMoreError("");
      void searchBearings({ q: term, brandId, city, offset: 0 })
        .then((page) => {
          if (generation.current !== current) return;
          setItems(page.items);
          setTotal(page.total);
          setOffset(page.items.length);
          setFacets(page.filters);
          setLoadedKey(requestKey);
          setErrorKey("");
          setRetrying(false);
        })
        .catch((caught) => {
          if (generation.current !== current) return;
          setError(
            caught instanceof ApiError ? caught.message : "Search could not be completed.",
          );
          setErrorKey(requestKey);
          setLoadedKey(requestKey);
          setRetrying(false);
        });
    }, delay);
    return () => clearTimeout(timer);
  }, [term, brandId, city, attempt, requestKey]);

  const busy = Boolean(term && (loadedKey !== requestKey || retrying));
  const searchError = errorKey === requestKey ? error : "";
  const visibleItems = loadedKey === requestKey ? items : [];
  const filterCount = Number(Boolean(filters.brand)) + Number(Boolean(filters.city));

  async function loadMore() {
    if (loadingMore || !term || offset >= total) return;
    const current = generation.current;
    setLoadingMore(true);
    setLoadMoreError("");
    try {
      const page = await searchBearings({ q: term, brandId, city, offset });
      if (generation.current !== current) return;
      setItems((existing) => [...existing, ...page.items]);
      setOffset((existing) => existing + page.items.length);
      setTotal(page.total);
      setFacets(page.filters);
    } catch (caught) {
      if (generation.current === current) {
        setLoadMoreError(
          caught instanceof Error ? caught.message : "Could not load more matches.",
        );
      }
    } finally {
      setLoadingMore(false);
    }
  }

  function clearQuery() {
    setQuery("");
    setFilters(emptyCatalogueFilters);
  }

  return (
    <Screen>
      <View style={styles.header}>
        <BrandLogo />
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Open account"
          onPress={() => router.push("/account")}
          style={styles.accountShortcut}
        >
          <Icon name="account" size={22} />
        </Pressable>
      </View>
      <View style={styles.intro}>
        <Typography variant="title" style={styles.title}>
          {term ? "Search results." : "Find your bearing."}
        </Typography>
        <Typography variant="caption">
          {term
            ? "Choose the bearing and brand that match."
            : "The right fit. For whatever comes next."}
        </Typography>
      </View>
      <View style={styles.searchRow}>
        <View style={styles.searchBox}>
          <Icon name="search" size={19} color={theme.colors.muted} />
          <TextInput
            accessibilityLabel="Search bearings"
            placeholder="Enter a bearing number to search"
            placeholderTextColor={theme.colors.muted}
            value={query}
            onChangeText={(value) => {
              setQuery(value);
              setFilters(emptyCatalogueFilters);
            }}
            autoCorrect={false}
            returnKeyType="search"
            style={styles.searchInput}
          />
          {!!query && (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Clear search"
              onPress={clearQuery}
              style={styles.clearSearch}
            >
              <Icon name="close" size={16} color={theme.colors.muted} />
            </Pressable>
          )}
        </View>
        {!!term && (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Open filters"
            accessibilityState={{ expanded: filtersOpen }}
            onPress={() => setFiltersOpen(true)}
            style={styles.filterButton}
          >
            <Icon name="filters" size={21} color={theme.colors.surface} />
            {filterCount > 0 && (
              <View style={styles.filterCount}>
                <Typography style={styles.filterCountText}>{filterCount}</Typography>
              </View>
            )}
          </Pressable>
        )}
      </View>
      {!term ? (
        <View style={styles.tips}>
          <Typography variant="eyebrow">A QUICK GUIDE</Typography>
          <View style={styles.tip}>
            <View style={styles.tipNumber}>
              <Typography style={styles.tipNumberText}>01</Typography>
            </View>
            <Typography style={styles.tipText}>Enter a bearing number to search.</Typography>
          </View>
          <View style={styles.tip}>
            <View style={styles.tipNumber}>
              <Typography style={styles.tipNumberText}>02</Typography>
            </View>
            <Typography style={styles.tipText}>
              Choose the brand and quantity you need.
            </Typography>
          </View>
          <View style={styles.tip}>
            <View style={styles.tipNumber}>
              <Typography style={styles.tipNumberText}>03</Typography>
            </View>
            <Typography style={styles.tipText}>
              Request a quote and choose how we reply.
            </Typography>
          </View>
        </View>
      ) : (
        <>
          {!!filterCount && (
            <View style={styles.appliedFilters}>
              <Typography style={styles.filterSummary}>
                {[filters.brand?.name, filters.city].filter(Boolean).join(" · ")}
              </Typography>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Clear all filters"
                onPress={() => setFilters(emptyCatalogueFilters)}
                style={styles.clearFilters}
              >
                <Typography style={styles.clearFiltersText}>Clear</Typography>
              </Pressable>
            </View>
          )}
          <View style={styles.sectionHeading}>
            <Typography variant="heading" style={styles.sectionTitle}>
              Matching bearings
            </Typography>
            <Typography style={styles.resultCount}>
              {busy ? "Searching" : `${total} ${total === 1 ? "match" : "matches"}`}
            </Typography>
          </View>
          {busy && (
            <View style={styles.loading}>
              <ActivityIndicator color={theme.colors.primary} />
            </View>
          )}
          {!!searchError && (
            <View style={styles.emptyState}>
              <Typography variant="heading">Search unavailable</Typography>
              <Typography variant="caption" style={styles.emptyCopy}>
                {searchError}
              </Typography>
              <Pressable
                accessibilityRole="button"
                onPress={() => {
                  setRetrying(true);
                  setAttempt((value) => value + 1);
                }}
                style={styles.resetSearch}
              >
                <Typography style={styles.clearFiltersText}>Try again</Typography>
              </Pressable>
            </View>
          )}
          {!busy &&
            !searchError &&
            visibleItems.map((item) => (
              <Pressable
                key={item.optionId}
                accessibilityRole="button"
                accessibilityLabel={`View bearing ${item.bearingNumber}, ${item.brand.name}`}
                onPress={() =>
                  router.push({
                    pathname: "/bearing/[id]",
                    params: {
                      id: item.bearingId,
                      brand: item.brand.name,
                      brandId: item.brand.id,
                      optionId: item.optionId,
                    },
                  })
                }
                style={({ pressed }) => [styles.productCard, pressed && styles.pressed]}
              >
                <View style={styles.productInfo}>
                  <View style={styles.productHeading}>
                    <Typography variant="heading" style={styles.productNumber}>
                      {item.bearingNumber}
                    </Typography>
                    <Icon name="arrow-right" size={21} color={theme.colors.ink} />
                  </View>
                </View>
                <View style={styles.cardFooter}>
                  <Typography style={styles.brandLine}>
                    {[item.brand.name, item.type].filter(Boolean).join(" · ")}
                  </Typography>
                  {!!item.city && (
                    <Typography style={styles.cityLine}>{item.city}</Typography>
                  )}
                </View>
              </Pressable>
            ))}
          {!busy && !searchError && !visibleItems.length && (
            <View style={styles.emptyState}>
              <Icon name="search" size={28} color={theme.colors.accent} />
              <Typography variant="heading">No matching bearings</Typography>
              <Typography variant="caption" style={styles.emptyCopy}>
                Try another bearing number or brand.
              </Typography>
              <Pressable
                accessibilityRole="button"
                onPress={
                  filterCount > 0
                    ? () => setFilters(emptyCatalogueFilters)
                    : clearQuery
                }
                style={styles.resetSearch}
              >
                <Typography style={styles.clearFiltersText}>
                  {filterCount > 0 ? "Clear filters" : "Clear search"}
                </Typography>
              </Pressable>
            </View>
          )}
          {!!loadMoreError && (
            <Typography accessibilityRole="alert" style={styles.loadMoreError}>
              {loadMoreError}
            </Typography>
          )}
          {!busy && !searchError && offset < total && (
            <Pressable
              accessibilityRole="button"
              onPress={() => void loadMore()}
              style={styles.loadMore}
            >
              {loadingMore ? (
                <ActivityIndicator color={theme.colors.primary} />
              ) : (
                <Typography style={styles.clearFiltersText}>Load more matches</Typography>
              )}
            </Pressable>
          )}
        </>
      )}
      {filtersOpen && (
        <CatalogueFilters
          value={filters}
          brands={facets.brands}
          cities={facets.cities}
          onClose={() => setFiltersOpen(false)}
          onApply={(value) => {
            setFilters(value);
            setFiltersOpen(false);
          }}
        />
      )}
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
  tips: { marginTop: 16, backgroundColor: theme.colors.surface, borderRadius: 24, padding: 22, gap: 19 },
  tip: { flexDirection: "row", alignItems: "center", gap: 13 },
  tipNumber: { width: 37, height: 37, borderRadius: 13, backgroundColor: theme.colors.primarySoft, alignItems: "center", justifyContent: "center" },
  tipNumberText: { color: theme.colors.primary, fontFamily: theme.fonts.bold, fontSize: 11 },
  tipText: { flex: 1, color: theme.colors.ink, fontFamily: theme.fonts.medium, fontSize: 14, lineHeight: 21 },
  appliedFilters: { flexDirection: "row", alignItems: "center", gap: 12 },
  filterSummary: { flex: 1, fontSize: 12, color: theme.colors.muted },
  clearFilters: { minHeight: 44, justifyContent: "center", paddingHorizontal: 6 },
  clearFiltersText: { fontFamily: theme.fonts.semibold, color: theme.colors.primary, fontSize: 12 },
  sectionHeading: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 10, marginTop: 4 },
  sectionTitle: { fontSize: 18, lineHeight: 25 },
  resultCount: { color: theme.colors.muted, fontSize: 12 },
  productCard: { backgroundColor: theme.colors.surface, borderRadius: theme.radius.lg, overflow: "hidden" },
  pressed: { opacity: 0.8 },
  productInfo: { paddingHorizontal: 21, paddingTop: 20, paddingBottom: 17 },
  productHeading: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  productNumber: { fontFamily: theme.fonts.bold, fontSize: 27, lineHeight: 34, letterSpacing: -0.6 },
  cardFooter: { paddingHorizontal: 21, paddingVertical: 11, backgroundColor: theme.colors.cardFooter, flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 10 },
  brandLine: { color: theme.colors.primary, fontSize: 11, fontFamily: theme.fonts.bold, letterSpacing: 0.5 },
  cityLine: { color: theme.colors.muted, fontSize: 11, fontFamily: theme.fonts.medium },
  emptyState: { minHeight: 190, justifyContent: "center", alignItems: "center", gap: 10, backgroundColor: theme.colors.surface, borderRadius: theme.radius.lg, padding: 22 },
  emptyCopy: { textAlign: "center" },
  resetSearch: { minHeight: 44, justifyContent: "center" },
  loading: { padding: 30 },
  loadMoreError: { color: "#A52F28", fontSize: 12, textAlign: "center" },
  loadMore: { minHeight: 52, alignItems: "center", justifyContent: "center" },
});
