import { useEffect, useMemo, useRef, useState } from "react";
import { router, useLocalSearchParams } from "expo-router";
import {
  ActivityIndicator,
  Image,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  View,
} from "react-native";
import { Button } from "@/components/button";
import { Field } from "@/components/field";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { Icon } from "@/components/icon";
import { QuantityPicker } from "@/components/quantity-picker";
import {
  checkAvailability,
  createQuote,
  getBearing,
  validQuantity,
  type BearingDetail,
} from "@/features/customer/api";
import { ApiError } from "@/features/auth/api";
import { useAuth } from "@/features/auth/provider";
import { goBack } from "@/navigation/back";
import { theme } from "@/theme/tokens";

export default function BearingScreen() {
  const {
    id,
    brand,
    brandId,
    optionId: initialOptionId,
  } = useLocalSearchParams<{
    id: string;
    brand?: string;
    brandId?: string;
    optionId?: string;
  }>();
  const [bearing, setBearing] = useState<BearingDetail | null>(null);
  const [loadedId, setLoadedId] = useState("");
  const [manualOption, setManualOption] = useState<{
    bearingId: string;
    id: string;
  } | null>(null);
  const [quantity, setQuantity] = useState("1");
  const [quantityScrolling, setQuantityScrolling] = useState(false);
  const [available, setAvailable] = useState<boolean | null>(null);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");
  const [availabilityLimited, setAvailabilityLimited] = useState(false);
  const [checkAttempt, setCheckAttempt] = useState(0);
  const [requestError, setRequestError] = useState("");
  const [replyVia, setReplyVia] = useState<"email" | "whatsapp" | null>(null);
  const [replyOpen, setReplyOpen] = useState(false);
  const [orderConsent, setOrderConsent] = useState(false);
  const [note, setNote] = useState("");
  const [refreshingProfile, setRefreshingProfile] = useState(false);
  const [busy, setBusy] = useState(false);
  const requestGeneration = useRef(0);
  const intent = useRef<string | null>(null);
  const auth = useAuth();

  useEffect(() => {
    if (!id) return;
    let active = true;
    void getBearing(id)
      .then((value) => {
        if (active) {
          setBearing(value);
          setError("");
          setLoadedId(id);
        }
      })
      .catch((caught) => {
        if (active) {
          setBearing(null);
          setError(
            caught instanceof Error ? caught.message : "Could not load this bearing.",
          );
          setLoadedId(id);
        }
      });
    return () => {
      active = false;
    };
  }, [id]);

  const brandOptions = useMemo(
    () =>
      bearing?.options.filter((item) => {
        if (brandId) return item.brand.id === brandId;
        if (brand) return item.brand.name === brand;
        return true;
      }) ?? [],
    [bearing, brandId, brand],
  );
  const preferredOptionId =
    manualOption?.bearingId === id ? manualOption.id : initialOptionId;
  const selectedOptionId = brandOptions.some((item) => item.id === preferredOptionId)
    ? preferredOptionId
    : brandOptions[0]?.id;
  const option = brandOptions.find((item) => item.id === selectedOptionId);

  function invalidateCheck() {
    requestGeneration.current += 1;
    setAvailable(null);
    setChecking(false);
    setError("");
    setAvailabilityLimited(false);
    setRequestError("");
    setOrderConsent(false);
    intent.current = null;
  }

  useEffect(() => {
    const count = validQuantity(quantity);
    if (!option || count === null || quantityScrolling) return;
    const current = ++requestGeneration.current;
    const timer = setTimeout(() => {
      setChecking(true);
      setError("");
      setAvailabilityLimited(false);
      setAvailable(null);
      void checkAvailability(option.id, count)
        .then((result) => {
          if (requestGeneration.current === current) setAvailable(result.available);
        })
        .catch((caught) => {
          if (requestGeneration.current === current) {
            const limited =
              caught instanceof ApiError &&
              caught.code === "availability_limit_reached";
            setAvailabilityLimited(limited);
            setError(
              limited
                ? "You have reached today's availability check limit. Please try again tomorrow."
                : caught instanceof Error
                  ? caught.message
                  : "Availability could not be checked.",
            );
          }
        })
        .finally(() => {
          if (requestGeneration.current === current) setChecking(false);
        });
    }, 650);
    return () => clearTimeout(timer);
  }, [option, quantity, quantityScrolling, checkAttempt]);

  const numericQuantity = validQuantity(quantity);
  async function refreshProfileForSheet() {
    if (refreshingProfile) return;
    setRefreshingProfile(true);
    setRequestError("");
    const ok = await auth.refreshProfile();
    if (!ok) {
      setRequestError("Could not load account details. Check your connection and try again.");
    }
    setRefreshingProfile(false);
  }

  async function submitQuote() {
    if (
      !bearing ||
      !option ||
      numericQuantity === null ||
      available === null ||
      !replyVia ||
      busy
    ) {
      return;
    }
    if (replyVia === "whatsapp" && !auth.profile?.phone) {
      setRequestError("Add a mobile number to your account before choosing WhatsApp.");
      return;
    }
    const key = intent.current ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    intent.current = key;
    setBusy(true);
    setRequestError("");
    try {
      const quote = await createQuote(
        {
          option_id: option.id,
          quantity: numericQuantity,
          reply_via: replyVia,
          order_consent: !available && orderConsent,
          note: note.trim() || null,
        },
        key,
      );
      intent.current = null;
      setReplyOpen(false);
      router.replace({
        pathname: "/request/[id]",
        params: { id: quote.id, created: "true" },
      });
    } catch (caught) {
      const apiError = caught instanceof ApiError ? caught : null;
      if (apiError?.code === "order_consent_required") {
        setAvailable(false);
        setOrderConsent(false);
        setRequestError(
          "Availability changed. Please confirm that you want us to order it before continuing.",
        );
        setReplyOpen(true);
      } else {
        setRequestError(
          apiError?.code === "phone_required"
            ? "Add a mobile number to your account before choosing WhatsApp."
            : caught instanceof Error
              ? caught.message
              : "We could not submit this request. Please retry.",
        );
      }
    } finally {
      setBusy(false);
    }
  }

  if (id && loadedId !== id) {
    return (
      <Screen>
        <ActivityIndicator color={theme.colors.primary} />
      </Screen>
    );
  }

  if (!bearing) {
    return (
      <Screen>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Back to results"
          onPress={() => goBack("/")}
          style={styles.backButton}
        >
          <Icon name="arrow-left" />
          <Typography>Search results</Typography>
        </Pressable>
        <Typography variant="title">Bearing unavailable</Typography>
        <Typography variant="caption">
          {error || "This item may have been removed from the catalogue."}
        </Typography>
        <Button title="Back to search" onPress={() => goBack("/")} />
      </Screen>
    );
  }

  return (
    <Screen>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Back to results"
        onPress={() => goBack("/")}
        style={styles.backButton}
      >
        <View style={styles.backCircle}>
          <Icon name="arrow-left" size={20} />
        </View>
        <Typography style={styles.backText}>Search results</Typography>
      </Pressable>
      <View style={styles.hero}>
        <View style={styles.heroCopy}>
          <Typography style={styles.eyebrow}>BEARING</Typography>
          <Typography
            testID="bearing-number"
            style={styles.heroNumber}
            numberOfLines={1}
            adjustsFontSizeToFit
            minimumFontScale={0.55}
          >
            {bearing.number}
          </Typography>
          <Typography variant="caption" style={styles.heroBrand}>
            {brand || option?.brand.name}
          </Typography>
        </View>
        <Image
          source={require("../../../assets/bearing-silver.png")}
          resizeMode="contain"
          style={styles.heroImage}
        />
      </View>
      {brandOptions.length > 1 && (
        <View style={styles.optionPicker}>
          <Typography style={styles.optionLabel}>Choose configuration</Typography>
          {brandOptions.map((item) => (
            <Pressable
              key={item.id}
              accessibilityRole="radio"
              accessibilityLabel={[item.brand.name, item.type, item.city]
                .filter(Boolean)
                .join(", ")}
              accessibilityState={{ checked: selectedOptionId === item.id }}
              onPress={() => {
                setManualOption({ bearingId: id ?? "", id: item.id });
                invalidateCheck();
              }}
              style={[
                styles.optionRow,
                selectedOptionId === item.id && styles.optionSelected,
              ]}
            >
              <View style={{ flex: 1 }}>
                <Typography style={styles.optionBrand}>{item.type}</Typography>
                {!!item.city && <Typography variant="caption">{item.city}</Typography>}
              </View>
              <View
                style={[styles.radio, selectedOptionId === item.id && styles.radioSelected]}
              />
            </Pressable>
          ))}
        </View>
      )}
      <View style={styles.quantityHeading}>
        <Typography variant="eyebrow">YOUR QUANTITY</Typography>
        <Typography variant="caption">Swipe or enter a number.</Typography>
      </View>
      <View style={styles.pickerCard}>
        <QuantityPicker
          value={quantity}
          onChange={(value) => {
            setQuantity(value);
            invalidateCheck();
          }}
          onScrollingChange={(scrolling) => {
            setQuantityScrolling(scrolling);
            if (scrolling) invalidateCheck();
          }}
        />
        {!!option && (
          <Typography style={styles.quantitySub}>
            {[option.brand.name, option.type, option.city].filter(Boolean).join(" · ")}
          </Typography>
        )}
      </View>
      <View style={styles.availability}>
        {checking ? (
          <View style={styles.statusLine}>
            <ActivityIndicator size="small" color={theme.colors.primary} />
            <Typography style={styles.statusText}>Checking availability…</Typography>
          </View>
        ) : error ? (
          <Typography accessibilityRole="alert" style={styles.error}>
            {error}
          </Typography>
        ) : available === true ? (
          <View style={styles.statusLine}>
            <View style={[styles.dot, styles.dotAvailable]} />
            <Typography style={styles.availableText}>Available</Typography>
          </View>
        ) : available === false ? (
          <>
            <View style={styles.statusLine}>
              <View style={[styles.dot, styles.dotUnavailable]} />
              <Typography style={styles.unavailableTitle}>
                Not available in this quantity
              </Typography>
            </View>
            <Typography variant="caption">We can order it for you on request.</Typography>
          </>
        ) : (
          <Typography variant="caption">
            Choose a quantity to check availability.
          </Typography>
        )}
      </View>
      {available !== null && !checking && !error && (
        <Button
          title="Request a quote"
          onPress={() => {
            setRequestError("");
            setReplyVia(null);
            setOrderConsent(false);
            setNote("");
            setReplyOpen(true);
          }}
          icon="arrow-right"
        />
      )}
      {!!error && !availabilityLimited && numericQuantity !== null && (
        <Button
          title="Try availability again"
          secondary
          onPress={() => {
            setError("");
            setCheckAttempt((value) => value + 1);
          }}
        />
      )}
      <Modal
        visible={replyOpen}
        transparent
        animationType="slide"
        onRequestClose={() => setReplyOpen(false)}
      >
        <KeyboardAvoidingView
          style={styles.modalOverlay}
          behavior={Platform.OS === "ios" ? "padding" : undefined}
        >
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Dismiss quote request"
            style={StyleSheet.absoluteFill}
            onPress={() => setReplyOpen(false)}
          />
          <View style={styles.sheet}>
            <View style={styles.sheetHandle} />
            <ScrollView
              keyboardShouldPersistTaps="handled"
              showsVerticalScrollIndicator={false}
              contentContainerStyle={styles.sheetScroll}
            >
              <Typography variant="heading">How should we reply?</Typography>
              <Typography variant="caption">
                Our team will email you with the request details and reply using your
                selection.
              </Typography>
              {!auth.profile && (
                <Pressable
                  accessibilityRole="button"
                  onPress={() => void refreshProfileForSheet()}
                  disabled={refreshingProfile}
                  style={styles.refreshProfileButton}
                >
                  <Typography style={styles.refreshProfileText}>
                    {refreshingProfile
                      ? "Refreshing account details…"
                      : "Refresh account details"}
                  </Typography>
                </Pressable>
              )}
              {(["email", "whatsapp"] as const).map((channel) => {
                const destination =
                  channel === "email" ? auth.profile?.email : auth.profile?.phone;
                return (
                  <Pressable
                    key={channel}
                    accessibilityRole="radio"
                    accessibilityState={{ checked: replyVia === channel }}
                    onPress={() => {
                      if (replyVia !== channel) intent.current = null;
                      setReplyVia(channel);
                      setRequestError("");
                    }}
                    style={[
                      styles.replyChoice,
                      replyVia === channel && styles.replyChoiceSelected,
                    ]}
                  >
                    <View style={{ flex: 1 }}>
                      <Typography style={styles.optionBrand}>
                        {channel === "email" ? "Email" : "WhatsApp"}
                      </Typography>
                      <Typography variant="caption">
                        {destination ||
                          (channel === "email"
                            ? "Email address unavailable"
                            : "Add a mobile number in your account")}
                      </Typography>
                    </View>
                    <View
                      style={[styles.radio, replyVia === channel && styles.radioSelected]}
                    />
                  </Pressable>
                );
              })}
              <Field
                label="Note (optional)"
                placeholder="Any delivery or specification details"
                value={note}
                onChangeText={(value) => {
                  if (value !== note) intent.current = null;
                  setNote(value);
                }}
                multiline
                maxLength={500}
                style={styles.noteInput}
              />
              {!available && (
                <Pressable
                  accessibilityRole="checkbox"
                  accessibilityState={{ checked: orderConsent }}
                  onPress={() => setOrderConsent((value) => !value)}
                  style={styles.consent}
                >
                  <View style={[styles.checkbox, orderConsent && styles.checkboxChecked]}>
                    {orderConsent && <Icon name="check" size={15} color="#fff" />}
                  </View>
                  <Typography style={styles.consentText}>
                    I agree that Bearing Badal may arrange to order this bearing for me.
                  </Typography>
                </Pressable>
              )}
              {!!requestError && (
                <Typography accessibilityRole="alert" style={styles.error}>
                  {requestError}
                </Typography>
              )}
              <Button
                title="Send quote request"
                onPress={submitQuote}
                busy={busy}
                disabled={!replyVia || (!available && !orderConsent)}
              />
              <Pressable
                accessibilityRole="button"
                onPress={() => setReplyOpen(false)}
                style={styles.cancel}
              >
                <Typography style={styles.cancelText}>Cancel</Typography>
              </Pressable>
            </ScrollView>
          </View>
        </KeyboardAvoidingView>
      </Modal>
    </Screen>
  );
}

const styles = StyleSheet.create({
  backButton: { minHeight: 44, flexDirection: "row", alignItems: "center", gap: 10 },
  backCircle: { width: 38, height: 38, borderRadius: 19, backgroundColor: theme.colors.surface, alignItems: "center", justifyContent: "center" },
  backText: { fontFamily: theme.fonts.medium, fontSize: 13 },
  hero: { minHeight: 150, borderRadius: 24, backgroundColor: theme.colors.surface, overflow: "hidden", padding: 20, justifyContent: "center" },
  heroCopy: { width: "58%", minWidth: 0 },
  eyebrow: { lineHeight: 16, color: theme.colors.primary, fontFamily: theme.fonts.semibold, letterSpacing: 1.5, fontSize: 10 },
  heroNumber: { fontFamily: theme.fonts.bold, color: theme.colors.ink, fontSize: 34, lineHeight: 44, letterSpacing: -1 },
  heroBrand: { fontFamily: theme.fonts.semibold, color: theme.colors.primary },
  heroImage: { position: "absolute", width: 180, height: 180, right: -25, top: -23, opacity: 0.9 },
  optionPicker: { backgroundColor: theme.colors.surface, borderRadius: 20, padding: 16, gap: 8 },
  optionLabel: { fontFamily: theme.fonts.semibold, fontSize: 12, marginBottom: 3 },
  optionRow: { minHeight: 58, flexDirection: "row", alignItems: "center", padding: 10, borderRadius: 14, gap: 10 },
  optionSelected: { backgroundColor: theme.colors.primarySoft },
  optionBrand: { fontFamily: theme.fonts.semibold, color: theme.colors.ink, fontSize: 14 },
  radio: { width: 19, height: 19, borderWidth: 1.5, borderColor: theme.colors.border, borderRadius: 10 },
  radioSelected: { borderColor: theme.colors.primary, backgroundColor: theme.colors.primary, borderWidth: 5 },
  quantityHeading: { gap: 4 },
  pickerCard: { backgroundColor: theme.colors.surface, borderRadius: 24, padding: 16, alignItems: "center", gap: 12 },
  quantitySub: { fontFamily: theme.fonts.semibold, color: theme.colors.muted, fontSize: 12 },
  availability: { backgroundColor: theme.colors.surface, borderRadius: 18, padding: 16, gap: 7, minHeight: 66, justifyContent: "center" },
  statusLine: { minHeight: 26, flexDirection: "row", alignItems: "center", gap: 9 },
  statusText: { color: theme.colors.muted },
  dot: { width: 9, height: 9, borderRadius: 5 },
  dotAvailable: { backgroundColor: "#258260" },
  dotUnavailable: { backgroundColor: "#BC7727" },
  availableText: { color: "#176A4D", fontFamily: theme.fonts.semibold },
  unavailableTitle: { color: theme.colors.ink, fontFamily: theme.fonts.semibold },
  error: { color: "#A52F28", lineHeight: 20 },
  modalOverlay: { flex: 1, backgroundColor: "rgba(25,30,41,0.30)", justifyContent: "flex-end", alignItems: "center" },
  sheet: { width: "100%", maxWidth: 640, maxHeight: "88%", borderTopLeftRadius: 30, borderTopRightRadius: 30, backgroundColor: theme.colors.surface, paddingHorizontal: 24, paddingTop: 14, paddingBottom: 26 },
  sheetScroll: { gap: 14 },
  sheetHandle: { width: 36, height: 4, borderRadius: 2, backgroundColor: theme.colors.border, alignSelf: "center", marginBottom: 12 },
  refreshProfileButton: { minHeight: 36, justifyContent: "center" },
  refreshProfileText: { color: theme.colors.primary, fontFamily: theme.fonts.semibold, fontSize: 12 },
  replyChoice: { minHeight: 66, paddingHorizontal: 14, paddingVertical: 10, borderRadius: 16, backgroundColor: theme.colors.background, flexDirection: "row", alignItems: "center", gap: 12 },
  replyChoiceSelected: { backgroundColor: theme.colors.primarySoft },
  noteInput: { minHeight: 72, textAlignVertical: "top" },
  consent: { flexDirection: "row", alignItems: "flex-start", gap: 11, paddingVertical: 5 },
  checkbox: { width: 23, height: 23, borderRadius: 7, borderWidth: 1.5, borderColor: theme.colors.border, alignItems: "center", justifyContent: "center" },
  checkboxChecked: { backgroundColor: theme.colors.primary, borderColor: theme.colors.primary },
  consentText: { flex: 1, fontSize: 13, lineHeight: 20, fontFamily: theme.fonts.medium },
  cancel: { minHeight: 40, alignItems: "center", justifyContent: "center" },
  cancelText: { color: theme.colors.muted, fontFamily: theme.fonts.semibold },
});
