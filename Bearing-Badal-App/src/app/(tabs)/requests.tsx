import { useCallback, useState } from "react";
import { router, useFocusEffect } from "expo-router";
import { Pressable, RefreshControl, StyleSheet, TextInput, View } from "react-native";
import { BrandLogo } from "@/components/brand-logo";
import { Icon } from "@/components/icon";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { RequestFilters, emptyRequestFilters } from "@/components/request-filters";
import { listQuotes, type Quote } from "@/features/customer/api";
import { theme } from "@/theme/tokens";

export default function RequestsScreen() {
  const [quotes, setQuotes] = useState<Quote[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState(emptyRequestFilters);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const term = query.trim().toLowerCase();
  const active = Boolean(filters.brand || filters.type || filters.minimum || filters.maximum);
  const visible = quotes.filter((q) =>
    (!term || `${q.reference} ${q.bearing} ${q.brand} ${q.type}`.toLowerCase().includes(term)) &&
    (!filters.brand || q.brand === filters.brand) &&
    (!filters.type || q.type === filters.type) &&
    (!filters.minimum || q.quantity >= Number(filters.minimum)) &&
    (!filters.maximum || q.quantity <= Number(filters.maximum)),
  );

  const refresh = useCallback(async (pull = false) => {
    if (pull) setRefreshing(true);
    else setLoading(true);
    setError("");
    try {
      const result = await listQuotes(0);
      setQuotes(result.items);
      setTotal(result.total);
      setOffset(result.items.length);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load your requests.");
    } finally {
      if (pull) setRefreshing(false);
      else setLoading(false);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      void refresh(false);
    }, [refresh]),
  );

  async function loadMore() {
    if (loading || offset >= total) return;
    setLoading(true);
    setError("");
    try {
      const result = await listQuotes(offset);
      setQuotes((current) => [...current, ...result.items]);
      setTotal(result.total);
      setOffset((current) => current + result.items.length);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load more requests.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Screen
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          onRefresh={() => void refresh(true)}
          tintColor={theme.colors.primary}
        />
      }
    >
      <BrandLogo />
      <View style={styles.intro}>
        <Typography variant="title">My Requests</Typography>
        <Typography variant="caption">Browse the bearings you have requested before.</Typography>
      </View>
      <View style={styles.searchRow}>
        <View style={styles.search}>
          <Icon name="search" size={18} color={theme.colors.muted} />
          <TextInput
            accessibilityLabel="Search requests"
            placeholder="Reference, bearing or brand"
            value={query}
            onChangeText={setQuery}
            autoCorrect={false}
            style={styles.input}
            placeholderTextColor={theme.colors.muted}
          />
        </View>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Filter requests"
          onPress={() => setFiltersOpen(true)}
          style={styles.filterButton}
        >
          <Icon name="filters" color="#fff" size={21} />
        </Pressable>
      </View>
      <View style={styles.summary}>
        <Typography variant="caption">
          {visible.length} {visible.length === 1 ? "request" : "requests"}
        </Typography>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Refresh requests"
          onPress={() => void refresh(false)}
          style={styles.clear}
        >
          <Typography style={styles.clearText}>Refresh</Typography>
        </Pressable>
        {active && (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Clear request filters"
            onPress={() => setFilters(emptyRequestFilters)}
            style={styles.clear}
          >
            <Typography style={styles.clearText}>Clear filters</Typography>
          </Pressable>
        )}
      </View>
      {offset < total && (term || active) && (
        <Typography variant="caption">
          Showing matches from {quotes.length} of {total} loaded requests. Tap Load more requests below for older ones.
        </Typography>
      )}
      <View style={styles.list}>
        {visible.map((quote) => (
          <Pressable
            key={quote.id}
            accessibilityRole="button"
            accessibilityLabel={`Open request ${quote.reference}`}
            onPress={() => router.push({ pathname: "/request/[id]", params: { id: quote.id } })}
            style={({ pressed }) => [styles.card, pressed && { opacity: 0.8 }]}
          >
            <View style={styles.cardBody}>
              <View style={styles.row}>
                <Typography variant="eyebrow">{quote.reference}</Typography>
                <Icon name="arrow-right" size={20} />
              </View>
              <Typography variant="heading">
                {quote.bearing} · {quote.brand}
              </Typography>
              <Typography variant="caption">{quote.type}</Typography>
              {quote.isBackorder && (
                <Typography style={styles.backorderTag}>Ordered on request</Typography>
              )}
            </View>
            <View style={styles.cardFooter}>
              <Typography style={styles.footerText}>Quantity: {quote.quantity}</Typography>
              <Typography style={styles.date}>
                {new Date(quote.createdAt).toLocaleDateString("en-GB", {
                  timeZone: "Asia/Karachi",
                })}
              </Typography>
            </View>
          </Pressable>
        ))}
      </View>
      {!visible.length && (
        <View style={styles.empty}>
          <Typography variant="heading">
            {quotes.length ? "No matching requests" : "No requests yet"}
          </Typography>
          <Typography variant="caption">
            {error ||
              (quotes.length
                ? "Try another search or change your filters."
                : loading
                  ? "Loading your requests…"
                  : "Your quote requests will appear here.")}
          </Typography>
        </View>
      )}
      {offset < total && (
        <Pressable
          accessibilityRole="button"
          onPress={() => void loadMore()}
          style={styles.clear}
        >
          <Typography style={styles.clearText}>
            {loading ? "Loading…" : "Load more requests"}
          </Typography>
        </Pressable>
      )}
      {filtersOpen && (
        <RequestFilters
          value={filters}
          brands={[...new Set(quotes.map((q) => q.brand))].sort()}
          types={[...new Set(quotes.map((q) => q.type))].sort()}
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
  intro: { gap: 5 },
  searchRow: { flexDirection: "row", gap: 9 },
  search: { flex: 1, minWidth: 0, flexDirection: "row", alignItems: "center", backgroundColor: theme.colors.surface, borderRadius: 17, paddingHorizontal: 13, gap: 8 },
  input: { flex: 1, minWidth: 0, minHeight: 54, fontFamily: theme.fonts.regular, fontSize: 12, color: theme.colors.ink },
  filterButton: { width: 54, height: 54, borderRadius: 17, backgroundColor: theme.colors.primary, alignItems: "center", justifyContent: "center" },
  summary: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  clear: { minHeight: 44, justifyContent: "center" },
  clearText: { color: theme.colors.primary, fontSize: 12, fontFamily: theme.fonts.semibold },
  list: { gap: 16 },
  card: { borderRadius: 24, backgroundColor: theme.colors.surface, overflow: "hidden" },
  cardBody: { padding: 20, gap: 9 },
  row: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 10 },
  backorderTag: { color: "#9C5B18", fontSize: 12, fontFamily: theme.fonts.semibold },
  cardFooter: { paddingVertical: 13, paddingHorizontal: 20, flexDirection: "row", justifyContent: "space-between", flexWrap: "wrap", gap: 8, backgroundColor: theme.colors.cardFooter },
  footerText: { fontFamily: theme.fonts.semibold, color: theme.colors.primary, fontSize: 12 },
  date: { color: theme.colors.muted, fontSize: 12 },
  empty: { padding: 22, backgroundColor: theme.colors.surface, borderRadius: 24, gap: 8 },
});
