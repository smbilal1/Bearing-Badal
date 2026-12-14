import { useEffect, useState } from "react";
import { Link } from "expo-router";
import { Pressable, StyleSheet, View } from "react-native";
import { Button } from "@/components/button";
import { BrandLogo } from "@/components/brand-logo";
import { Field } from "@/components/field";
import { Icon } from "@/components/icon";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { ApiError } from "@/features/auth/api";
import { useAuth } from "@/features/auth/provider";
import { theme } from "@/theme/tokens";

function normalizePhone(raw: string): string | null {
  let value = raw.replace(/[\s\-().]/g, "");
  if (value.startsWith("00")) value = `+${value.slice(2)}`;
  return /^\+[1-9][0-9]{7,14}$/.test(value) ? value : null;
}

export default function SignupScreen() {
  const auth = useAuth();
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"details" | "verify">("details");
  const [resendCooldown, setResendCooldown] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = setInterval(() => {
      setResendCooldown((current) => (current > 1 ? current - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [resendCooldown]);

  async function submitDetails() {
    setError("");
    setNotice("");
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) {
      setError("Enter a valid email address.");
      return;
    }
    const normalizedPhone = normalizePhone(phone);
    if (!normalizedPhone) {
      setError("Enter your mobile number with country code, e.g. +92 300 1234567.");
      return;
    }
    if (password.length < 10 || password.length > 128) {
      setError("Choose a password between 10 and 128 characters.");
      return;
    }
    setBusy(true);
    try {
      await auth.signup(email, password, normalizedPhone);
      setStep("verify");
      setResendCooldown(60);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "We could not start signup. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function verify() {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      await auth.verifySignup(email, code, password);
      setPassword("");
      setCode("");
    } catch (caught) {
      const apiError = caught instanceof ApiError ? caught : null;
      setError(
        apiError?.code === "invalid_code"
          ? "That code is incorrect or expired. Request a new one to try again."
          : caught instanceof Error
            ? caught.message
            : "We could not verify your email. Try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function resend() {
    if (busy || resendCooldown > 0) return;
    setError("");
    setNotice("");
    setBusy(true);
    try {
      await auth.resendSignupCode(email);
      setNotice("A new verification code has been requested.");
      setResendCooldown(60);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "We could not resend the code.");
    } finally {
      setBusy(false);
    }
  }

  function editDetails() {
    setStep("details");
    setCode("");
    setError("");
    setNotice("");
    setResendCooldown(0);
  }

  return (
    <Screen>
      <BrandLogo />
      <Typography variant="eyebrow">CUSTOMER ACCOUNT</Typography>
      <Typography variant="title">
        {step === "details" ? "Create your account." : "Check your email."}
      </Typography>
      <Typography variant="caption">
        {step === "details"
          ? "Your account has five days of access while approval is pending."
          : `Enter the verification code sent to ${email}.`}
      </Typography>
      <View style={styles.card}>
        {step === "details" ? (
          <>
            <Field
              label="Email"
              value={email}
              onChangeText={(value) => {
                setEmail(value);
                setError("");
              }}
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="email-address"
              textContentType="emailAddress"
              autoComplete="email"
            />
            <Field
              label="Mobile number"
              value={phone}
              onChangeText={(value) => {
                setPhone(value);
                setError("");
              }}
              placeholder="+92 300 1234567"
              autoCapitalize="none"
              keyboardType="phone-pad"
              textContentType="telephoneNumber"
              autoComplete="tel"
            />
            <Field
              label="Password"
              value={password}
              onChangeText={(value) => {
                setPassword(value);
                setError("");
              }}
              secureTextEntry={!showPassword}
              autoCapitalize="none"
              textContentType="newPassword"
              autoComplete="new-password"
              right={
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={showPassword ? "Hide password" : "Show password"}
                  onPress={() => setShowPassword((value) => !value)}
                  style={styles.visibilityButton}
                >
                  <Icon
                    name={showPassword ? "eye-off" : "eye"}
                    color={theme.colors.accent}
                    size={20}
                  />
                </Pressable>
              }
            />
            <Typography variant="caption" style={styles.note}>
              Email verification is required before you can use the app.
            </Typography>
            {!!error && (
              <Typography accessibilityRole="alert" style={styles.error}>
                {error}
              </Typography>
            )}
            <Button title="Continue" onPress={submitDetails} busy={busy} />
          </>
        ) : (
          <>
            <Field
              label="Verification code"
              value={code}
              onChangeText={(value) => {
                setCode(value.replace(/\D/g, "").slice(0, 6));
                setError("");
                setNotice("");
              }}
              keyboardType="number-pad"
              autoComplete="one-time-code"
              maxLength={6}
            />
            {!!notice && <Typography style={styles.note}>{notice}</Typography>}
            {!!error && (
              <Typography accessibilityRole="alert" style={styles.error}>
                {error}
              </Typography>
            )}
            <Button title="Verify email and continue" onPress={verify} busy={busy} />
            <Pressable
              accessibilityRole="button"
              onPress={resend}
              disabled={busy || resendCooldown > 0}
              style={[
                styles.secondaryAction,
                (busy || resendCooldown > 0) && styles.disabled,
              ]}
            >
              <Typography style={styles.link}>
                {resendCooldown > 0
                  ? `Send a new code (${resendCooldown}s)`
                  : "Send a new code"}
              </Typography>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              onPress={editDetails}
              disabled={busy}
              style={styles.secondaryAction}
            >
              <Typography style={styles.mutedLink}>
                Edit email or mobile number
              </Typography>
            </Pressable>
          </>
        )}
      </View>
      <Link href="/login" asChild>
        <Pressable accessibilityRole="button" style={styles.secondaryAction}>
          <Typography style={styles.link}>Back to sign in</Typography>
        </Pressable>
      </Link>
    </Screen>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: theme.colors.surface, borderRadius: theme.radius.lg, padding: 20, gap: 16 },
  visibilityButton: { minWidth: 48, minHeight: 50, alignItems: "center", justifyContent: "center" },
  note: { lineHeight: 19 },
  error: { color: "#A52F28", lineHeight: 20 },
  secondaryAction: { minHeight: 44, alignItems: "center", justifyContent: "center" },
  disabled: { opacity: 0.55 },
  link: { color: theme.colors.primary, fontFamily: theme.fonts.semibold },
  mutedLink: { color: theme.colors.muted, fontFamily: theme.fonts.medium },
});
