import { useState } from "react";
import { Link } from "expo-router";
import { Pressable, StyleSheet, View } from "react-native";
import { Button } from "@/components/button";
import { BrandLogo } from "@/components/brand-logo";
import { Field } from "@/components/field";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { ApiError } from "@/features/auth/api";
import { useAuth } from "@/features/auth/provider";
import { demoEnabled, useDemo } from "@/features/demo/provider";
import { theme } from "@/theme/tokens";

export default function SignupScreen() {
  const auth = useAuth();
  const demo = useDemo();
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"details" | "verify">("details");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submitDetails() {
    setError("");
    if (!email.includes("@") || phone.trim().replace(/\D/g, "").length < 8) {
      setError("Enter a valid email address and mobile number.");
      return;
    }
    if (password.length < 10 || password.length > 128) {
      setError("Choose a password between 10 and 128 characters.");
      return;
    }
    setBusy(true);
    try {
      if (demoEnabled) demo.signup(email, password, phone);
      else await auth.signup(email, password, phone);
      setStep("verify");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "We could not start signup. Try again.");
    } finally { setBusy(false); }
  }

  async function verify() {
    setError("");
    setBusy(true);
    try {
      if (demoEnabled) demo.verifySignup(email, code, password);
      else await auth.verifySignup(email, code, password);
      setPassword("");
      setCode("");
    } catch (caught) {
      const apiError = caught instanceof ApiError ? caught : null;
      setError(apiError?.code === "invalid_code" ? "That code is incorrect or expired. Request a new one to try again." : caught instanceof Error ? caught.message : "We could not verify your email. Try again.");
    } finally { setBusy(false); }
  }

  async function resend() {
    setError("");
    setBusy(true);
    try {
      if (demoEnabled) setError("Use 482913 for this demo.");
      else { await auth.resendSignupCode(email); setError("A new verification code has been requested."); }
    } catch (caught) { setError(caught instanceof Error ? caught.message : "We could not resend the code."); }
    finally { setBusy(false); }
  }

  return <Screen>
    <BrandLogo />
    <Typography variant="eyebrow">CUSTOMER ACCOUNT</Typography>
    <Typography variant="title">{step === "details" ? "Create your account." : "Check your email."}</Typography>
    <Typography variant="caption">{step === "details" ? "Your account has five days of access while approval is pending." : `Enter the verification code sent to ${email}.`}</Typography>
    <View style={styles.card}>
      {step === "details" ? <>
        <Field label="Email" value={email} onChangeText={(value) => { setEmail(value); setError(""); }} autoCapitalize="none" autoCorrect={false} keyboardType="email-address" textContentType="emailAddress" autoComplete="email" />
        <Field label="Mobile number" value={phone} onChangeText={(value) => { setPhone(value); setError(""); }} placeholder="+92 300 1234567" autoCapitalize="none" keyboardType="phone-pad" textContentType="telephoneNumber" autoComplete="tel" />
        <Field label="Password" value={password} onChangeText={(value) => { setPassword(value); setError(""); }} secureTextEntry autoCapitalize="none" textContentType="newPassword" autoComplete="new-password" />
        <Typography variant="caption" style={styles.note}>Email verification is required before you can use the app.</Typography>
        {!!error && <Typography accessibilityRole="alert" style={styles.error}>{error}</Typography>}
        <Button title="Continue" onPress={submitDetails} busy={busy} />
      </> : <>
        <Field label="Verification code" value={code} onChangeText={(value) => { setCode(value.replace(/\D/g, "").slice(0, 6)); setError(""); }} keyboardType="number-pad" autoComplete="one-time-code" maxLength={6} />
        {!!error && <Typography accessibilityRole="alert" style={styles.error}>{error}</Typography>}
        <Button title="Verify email and continue" onPress={verify} busy={busy} />
        <Pressable accessibilityRole="button" onPress={resend} disabled={busy} style={styles.secondaryAction}><Typography style={styles.link}>Send a new code</Typography></Pressable>
      </>}
    </View>
    <Link href="/login" asChild><Pressable accessibilityRole="button" style={styles.secondaryAction}><Typography style={styles.link}>Back to sign in</Typography></Pressable></Link>
  </Screen>;
}

const styles = StyleSheet.create({
  card: { backgroundColor: theme.colors.surface, borderRadius: theme.radius.lg, padding: 20, gap: 16 },
  note: { lineHeight: 19 },
  error: { color: "#A52F28", lineHeight: 20 },
  secondaryAction: { minHeight: 44, alignItems: "center", justifyContent: "center" },
  link: { color: theme.colors.primary, fontFamily: theme.fonts.semibold },
});
