import { useRef, useState } from "react";
import {
  ActivityIndicator, Image, KeyboardAvoidingView, Platform, Pressable,
  ScrollView, StyleSheet, Text, TextInput, View, useWindowDimensions,
} from "react-native";
import type { TextInputInstance } from "react-native";
import { Link } from "expo-router";
import type { Href } from "expo-router";
import { SafeAreaView, useSafeAreaInsets } from "react-native-safe-area-context";
import { StatusBar } from "expo-status-bar";
import { BrandLogo } from "@/components/brand-logo";
import { Icon } from "@/components/icon";
import { demoEnabled, useDemo } from "@/features/demo/provider";
import { ApiError } from "@/features/auth/api";
import { useAuth } from "@/features/auth/provider";
import { theme } from "@/theme/tokens";

export default function LoginScreen() {
  const demo = useDemo();
  const auth = useAuth();
  const { width, height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const passwordInput = useRef<TextInputInstance>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [focused, setFocused] = useState<"email" | "password" | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [viewportHeight, setViewportHeight] = useState<number | null>(null);
  const [dockContentHeight, setDockContentHeight] = useState(460);
  const frameWidth = Math.min(width, 480);
  const frameHeight = viewportHeight ?? Math.max(height - insets.top - insets.bottom, 1);
  // Reserve the measured form, its padding and bottom margin before sizing the artwork.
  const heroHeight = Math.max(100, Math.min(350, frameHeight - dockContentHeight - 64));
  const bearingSize = Math.min(frameWidth * 0.86, heroHeight + 30);

  async function submit() {
    if (busy) return;
    setError("");
    auth.clearAccessMessage();
    setBusy(true);
    try {
      if (demoEnabled) {
        demo.signInWithPassword(email, password);
      } else {
        await auth.signIn(email, password);
      }
      setPassword("");
    } catch (caught) {
      if (caught instanceof ApiError && caught.code === "trial_expired") {
        setError("Your five-day access window has ended. Once an administrator approves your account, you can sign in again.");
      } else if (caught instanceof ApiError && caught.code === "account_disabled") {
        setError("This account is currently disabled. Please contact Bearing Badal.");
      } else {
        setError(caught instanceof Error ? caught.message : "Sign-in failed. Please try again.");
      }
    } finally { setBusy(false); }
  }

  return (
    <SafeAreaView style={styles.screen}>
      <StatusBar style="dark" />
      <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <View style={styles.flex} onLayout={(event) => setViewportHeight(event.nativeEvent.layout.height)}>
        <ScrollView contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled" showsVerticalScrollIndicator={false} bounces={false} alwaysBounceVertical={false}>
          <View style={[styles.scene, { width: frameWidth, minHeight: frameHeight }]}>
            <View style={[styles.hero, { height: heroHeight }]}>
              <View style={styles.header}>
                <BrandLogo />
                <Text style={styles.portal}>CUSTOMER{"\n"}PORTAL</Text>
              </View>
              <Image
                source={require("../../assets/bearing-silver.png")}
                accessible={false}
                resizeMode="contain"
                style={[styles.bearing, { width: bearingSize, height: bearingSize, left: (frameWidth - bearingSize) / 2 + 18, top: heroHeight - bearingSize + 63 }]}
              />
              <Text style={styles.heroNote}>PRECISION IN MOTION.</Text>
            </View>

            <View style={styles.panel}>
              <View onLayout={(event) => setDockContentHeight(event.nativeEvent.layout.height)}>
              <View style={styles.introduction}>
                <Text style={styles.eyebrow}>YOUR NEXT MOVE STARTS HERE</Text>
                <Text accessibilityRole="header" style={styles.title}>Welcome back.</Text>
                <Text style={styles.subtitle}>Sign in to search bearings and request a quote.</Text>
              </View>
              <View style={styles.form}>
                <View style={styles.field}>
                  <Text style={styles.label}>Email</Text>
                  <TextInput
                    accessibilityLabel="Email"
                    placeholder="Enter your email address"
                    placeholderTextColor={theme.colors.muted}
                    value={email}
                    onChangeText={(value) => { setEmail(value); setError(""); }}
                    onFocus={() => setFocused("email")}
                    onBlur={() => setFocused(null)}
                    autoCapitalize="none" autoCorrect={false}
                    textContentType="emailAddress" autoComplete="email"
                    returnKeyType="next"
                    onSubmitEditing={() => passwordInput.current?.focus()}
                    selectionColor={theme.colors.primary}
                    style={[styles.input, focused === "email" && styles.focused]}
                  />
                </View>
                <View style={styles.field}>
                  <Text style={styles.label}>Password</Text>
                  <View style={[styles.passwordBox, focused === "password" && styles.focused]}>
                    <TextInput
                      ref={passwordInput} accessibilityLabel="Password"
                      placeholder="Enter your password" placeholderTextColor={theme.colors.muted}
                      value={password}
                      onChangeText={(value) => { setPassword(value); setError(""); }}
                      onFocus={() => setFocused("password")}
                      onBlur={() => setFocused(null)}
                      secureTextEntry={!showPassword} autoCapitalize="none" autoCorrect={false}
                      textContentType="password" autoComplete="current-password"
                      returnKeyType="go" onSubmitEditing={submit}
                      selectionColor={theme.colors.primary} style={styles.passwordInput}
                    />
                    <Pressable accessibilityRole="button" accessibilityLabel={showPassword ? "Hide password" : "Show password"} onPress={() => setShowPassword((value) => !value)} style={styles.visibilityButton}>
                      <Icon name={showPassword ? "eye-off" : "eye"} color={theme.colors.accent} size={20} />
                    </Pressable>
                  </View>
                </View>
                {!!auth.accessMessage && <Text accessibilityRole="alert" style={styles.error}>{auth.accessMessage}</Text>}
                {!!error && <Text accessibilityRole="alert" style={styles.error}>{error}</Text>}
                <Pressable accessibilityRole="button" accessibilityLabel="Sign in" accessibilityState={{ disabled: busy, busy }} disabled={busy} onPress={submit} style={({ pressed }) => [styles.submit, pressed && styles.pressed, busy && styles.disabled]}>
                  {busy ? <ActivityIndicator color="#FFFFFF" /> : <><Text style={styles.submitLabel}>Sign in</Text><Icon name="arrow-right" size={21} color="#FFFFFF" /></>}
                </Pressable>
              </View>
              <View style={styles.footer}>
                <Link href={"/signup" as Href} asChild><Pressable accessibilityRole="button" style={styles.setupButton}><Text style={styles.setupLink}>Create an account</Text><Icon name="arrow-right" size={15} color={theme.colors.primary} /></Pressable></Link>
                <Link href="/activate" asChild><Pressable accessibilityRole="button" style={styles.setupButton}><Text style={styles.footerText}>Have a setup code?</Text></Pressable></Link>
              </View>
              </View>
            </View>
          </View>
        </ScrollView>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  screen: { flex: 1, backgroundColor: theme.colors.background },
  scrollContent: { flexGrow: 1, alignItems: "center" },
  scene: { alignSelf: "center", overflow: "hidden" },
  hero: { position: "relative", zIndex: 0 },
  header: { paddingHorizontal: 26, paddingTop: 18, flexDirection: "row", alignItems: "center", justifyContent: "space-between", zIndex: 1 },
  portal: { color: theme.colors.accent, fontFamily: theme.fonts.medium, fontSize: 9, lineHeight: 14, letterSpacing: 1.8, textAlign: "right" },
  bearing: { position: "absolute", transform: [{ rotate: "-12deg" }] },
  heroNote: { position: "absolute", left: 27, bottom: 22, fontFamily: theme.fonts.medium, fontSize: 8, letterSpacing: 1.8, color: theme.colors.accent, transform: [{ rotate: "-90deg" }], transformOrigin: "left top" },
  panel: { zIndex: 1, flexGrow: 1, marginHorizontal: 12, marginBottom: 12, padding: 26, borderRadius: theme.radius.dock, backgroundColor: theme.colors.surface },
  introduction: { gap: 8 },
  eyebrow: { fontFamily: theme.fonts.semibold, color: theme.colors.primary, fontSize: 9, letterSpacing: 1.35, lineHeight: 15 },
  title: { fontFamily: theme.fonts.bold, color: theme.colors.ink, fontSize: 31, lineHeight: 39, letterSpacing: -1.1 },
  subtitle: { fontFamily: theme.fonts.regular, color: theme.colors.muted, fontSize: 14, lineHeight: 21, maxWidth: 300 },
  form: { marginTop: 25, gap: 18 },
  field: { gap: 8 },
  label: { fontFamily: theme.fonts.medium, color: theme.colors.ink, fontSize: 12, lineHeight: 18 },
  input: { minHeight: 54, borderWidth: 1, borderColor: theme.colors.input, backgroundColor: theme.colors.input, borderRadius: 16, paddingHorizontal: 16, paddingVertical: 13, fontFamily: theme.fonts.regular, fontSize: 14, color: theme.colors.ink },
  focused: { borderColor: theme.colors.primary, backgroundColor: theme.colors.surface },
  passwordBox: { flexDirection: "row", alignItems: "center", borderWidth: 1, borderColor: theme.colors.input, backgroundColor: theme.colors.input, borderRadius: 16, minHeight: 54 },
  passwordInput: { flex: 1, minWidth: 0, minHeight: 52, paddingHorizontal: 16, paddingVertical: 13, fontFamily: theme.fonts.regular, color: theme.colors.ink, fontSize: 14 },
  visibilityButton: { minWidth: 48, minHeight: 50, alignItems: "center", justifyContent: "center" },
  error: { color: "#B42318", fontFamily: theme.fonts.regular, fontSize: 13, lineHeight: 18 },
  submit: { minHeight: 55, borderRadius: 17, backgroundColor: theme.colors.primary, flexDirection: "row", alignItems: "center", justifyContent: "space-between", paddingHorizontal: 20, marginTop: 4 },
  submitLabel: { color: "#fff", fontFamily: theme.fonts.semibold, fontSize: 15 },
  pressed: { opacity: 0.82 },
  disabled: { opacity: 0.55 },
  footer: { marginTop: "auto", paddingTop: 20, flexDirection: "row", flexWrap: "wrap", justifyContent: "center", alignItems: "center", columnGap: 5 },
  footerText: { color: theme.colors.muted, fontFamily: theme.fonts.regular, fontSize: 12 },
  setupButton: { minHeight: 44, flexDirection: "row", alignItems: "center", gap: 7 },
  setupLink: { color: theme.colors.primary, fontFamily: theme.fonts.semibold, fontSize: 12 },
});
