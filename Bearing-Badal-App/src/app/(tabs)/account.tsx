import { useState } from "react";
import { router } from "expo-router";
import Constants from "expo-constants";
import { Pressable, RefreshControl, StyleSheet, View } from "react-native";
import { Button } from "@/components/button";
import { BrandLogo } from "@/components/brand-logo";
import { Icon } from "@/components/icon";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { useAuth } from "@/features/auth/provider";
import { ApiError } from "@/features/auth/api";
import { theme } from "@/theme/tokens";

export default function AccountScreen() {
  const auth = useAuth();
  const [busy, setBusy] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const profile = auth.profile;
  const appVersion = Constants.expoConfig?.version ?? "0.1.0";
  const details = [
    { label: "Email", value: profile?.email },
    { label: "Mobile", value: profile?.phone },
    { label: "Company", value: profile?.company_name },
    { label: "Contact", value: profile?.contact_name },
  ].filter((item) => Boolean(item.value));

  async function refreshProfile() {
    if (refreshing) return;
    setRefreshing(true);
    setError("");
    const ok = await auth.refreshProfile();
    if (!ok) {
      setError("Could not refresh account details. Check your connection and try again.");
    }
    setRefreshing(false);
  }

  async function signOut() {
    setBusy(true);
    setError("");
    try {
      await auth.signOut();
    } catch (caught) {
      setError(
        caught instanceof ApiError && caught.code === "network_error"
          ? "Signed out on this device. Server logout could not be confirmed while offline."
          : "Sign-out could not be completed. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          onRefresh={() => void refreshProfile()}
          tintColor={theme.colors.primary}
        />
      }
    >
      <BrandLogo />
      <View style={styles.intro}>
        <Typography variant="title">My account.</Typography>
        <Typography variant="caption">
          Your business. Your requests. All in one place.
        </Typography>
      </View>
      <View style={styles.profileCard}>
        <View style={styles.profileTop}>
          <View style={styles.avatar}>
            <Icon name="account" size={29} color={theme.colors.primary} />
          </View>
          <View style={styles.profileIdentity}>
            <Typography variant="eyebrow" style={styles.profileLabel}>
              CUSTOMER ACCOUNT
            </Typography>
            <Typography variant="heading" style={styles.company}>
              {profile?.email || "Your account"}
            </Typography>
            {!!profile && (
              <Typography variant="caption">
                {profile.access_status === "approved"
                  ? "Approved account"
                  : `Access while approval is pending${
                      profile.trial_ends_at
                        ? ` · until ${new Date(profile.trial_ends_at).toLocaleDateString("en-GB", {
                            timeZone: "Asia/Karachi",
                          })}`
                        : ""
                    }`}
              </Typography>
            )}
          </View>
        </View>
        <View style={styles.profileBottom}>
          <Typography style={styles.username}>
            {profile?.phone || "Profile unavailable offline"}
          </Typography>
        </View>
      </View>

      <View style={styles.section}>
        <Typography variant="heading" style={styles.sectionHeading}>
          Account details
        </Typography>
        <View style={styles.detailsCard}>
          {details.map((item, index) => (
            <View
              key={item.label}
              style={[styles.detailRow, index > 0 && styles.rowDivider]}
            >
              <Typography variant="caption" style={styles.detailLabel}>
                {item.label}
              </Typography>
              <Typography style={styles.detailValue}>{item.value}</Typography>
            </View>
          ))}
          {!profile && (
            <View style={styles.offlineBox}>
              <Typography variant="caption">
                Account details are unavailable while offline.
              </Typography>
              <Pressable
                accessibilityRole="button"
                onPress={() => void refreshProfile()}
                disabled={refreshing}
                style={styles.refreshAction}
              >
                <Typography style={styles.refreshText}>
                  {refreshing ? "Refreshing…" : "Refresh account details"}
                </Typography>
              </Pressable>
            </View>
          )}
        </View>
      </View>

      <Pressable
        accessibilityRole="button"
        accessibilityLabel="View My Requests"
        onPress={() => router.push("/requests")}
        style={({ pressed }) => [styles.requestLink, pressed && styles.pressed]}
      >
        <View style={styles.menuIcon}>
          <Icon name="requests" color={theme.colors.primary} size={22} />
        </View>
        <View style={styles.menuCopy}>
          <Typography style={styles.menuTitle}>My requests</Typography>
          <Typography variant="caption" style={styles.menuSubtitle}>
            Review your quote requests
          </Typography>
        </View>
        <Icon name="arrow-right" size={20} />
      </Pressable>

      <View style={styles.support}>
        <Icon name="help" size={21} color={theme.colors.accent} />
        <View style={styles.menuCopy}>
          <Typography style={styles.supportTitle}>Here to help</Typography>
          <Typography variant="caption" style={styles.supportCopy}>
            For account access, password resets or quote enquiries, contact Bearing
            Badal.
          </Typography>
        </View>
      </View>
      {!!error && (
        <Typography accessibilityRole="alert" style={styles.error}>
          {error}
        </Typography>
      )}
      <Button title="Sign out" onPress={signOut} busy={busy} icon="log-out" />
      <Typography style={styles.footer}>Bearing Badal · {appVersion}</Typography>
    </Screen>
  );
}

const styles = StyleSheet.create({
  intro: { gap: 5 },
  profileCard: { backgroundColor: "#EAECEB", borderRadius: 24, padding: 21, gap: 20 },
  profileTop: { flexDirection: "row", alignItems: "center", gap: 15 },
  avatar: { width: 60, height: 60, borderRadius: 20, backgroundColor: theme.colors.surface, alignItems: "center", justifyContent: "center" },
  profileIdentity: { flex: 1, gap: 3 },
  profileLabel: { fontSize: 9, lineHeight: 14, letterSpacing: 1 },
  company: { fontSize: 19, lineHeight: 25, letterSpacing: -0.4 },
  profileBottom: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 7, borderTopWidth: 1, borderTopColor: "#D6DAD9", paddingTop: 14 },
  username: { color: theme.colors.ink, fontFamily: theme.fonts.medium, fontSize: 12 },
  section: { gap: 12 },
  sectionHeading: { fontSize: 18 },
  detailsCard: { borderRadius: 20, backgroundColor: theme.colors.surface, paddingHorizontal: 18 },
  detailRow: { paddingVertical: 15, flexDirection: "row", alignItems: "flex-start", gap: 15 },
  rowDivider: { borderTopWidth: 1, borderTopColor: theme.colors.border },
  detailLabel: { width: 70, fontSize: 12, lineHeight: 20 },
  detailValue: { flex: 1, textAlign: "right", fontFamily: theme.fonts.medium, fontSize: 13, lineHeight: 20 },
  offlineBox: { paddingVertical: 18, gap: 8 },
  refreshAction: { minHeight: 36, justifyContent: "center" },
  refreshText: { color: theme.colors.primary, fontFamily: theme.fonts.semibold, fontSize: 12 },
  requestLink: { flexDirection: "row", alignItems: "center", gap: 13, backgroundColor: theme.colors.surface, borderRadius: 20, padding: 17 },
  menuIcon: { width: 42, height: 42, borderRadius: 14, alignItems: "center", justifyContent: "center", backgroundColor: theme.colors.primarySoft },
  menuCopy: { flex: 1, gap: 3 },
  menuTitle: { fontFamily: theme.fonts.semibold, fontSize: 15 },
  menuSubtitle: { fontSize: 12, lineHeight: 18 },
  pressed: { opacity: 0.75 },
  support: { flexDirection: "row", alignItems: "flex-start", gap: 12, paddingHorizontal: 3 },
  supportTitle: { fontFamily: theme.fonts.semibold, fontSize: 14 },
  supportCopy: { fontSize: 12, lineHeight: 19 },
  error: { color: "#A52F28", lineHeight: 20 },
  footer: { color: theme.colors.muted, fontSize: 11, textAlign: "center", marginBottom: 4 },
});
