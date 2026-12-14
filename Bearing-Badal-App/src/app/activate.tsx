import { useState } from "react";
import { Pressable, StyleSheet } from "react-native";
import { Button } from "@/components/button";
import { Card } from "@/components/card";
import { Field } from "@/components/field";
import { Icon } from "@/components/icon";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { ApiError } from "@/features/auth/api";
import { useAuth } from "@/features/auth/provider";
import { goBack } from "@/navigation/back";
import { theme } from "@/theme/tokens";

export default function ActivateScreen() {
  const auth = useAuth();
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit() {
    if (busy) return;
    setError("");
    if (password.length < 10 || password.length > 128) {
      setError("Choose a password between 10 and 128 characters.");
      return;
    }
    if (password !== confirmation) {
      setError("Your passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await auth.activate(email, code, password);
      setPassword("");
      setConfirmation("");
    } catch (caught) {
      setError(
        caught instanceof ApiError || caught instanceof Error
          ? caught.message
          : "We could not set your password. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  const toggleButton = (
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
  );

  return (
    <Screen>
      <Button
        title="Back to sign in"
        secondary
        onPress={() => goBack("/login")}
      />
      <Typography variant="eyebrow">FIRST LOGIN / PASSWORD RESET</Typography>
      <Typography variant="title">Make it yours.</Typography>
      <Typography variant="caption">
        Choose a password using the setup code provided by the business.
      </Typography>
      <Card>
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
          autoComplete="email"
        />
        <Field
          label="Setup code"
          value={code}
          onChangeText={(value) => {
            setCode(value);
            setError("");
          }}
          autoCapitalize="characters"
          autoCorrect={false}
        />
        <Field
          label="New password"
          value={password}
          onChangeText={(value) => {
            setPassword(value);
            setError("");
          }}
          secureTextEntry={!showPassword}
          autoCapitalize="none"
          right={toggleButton}
        />
        <Field
          label="Confirm password"
          value={confirmation}
          onChangeText={(value) => {
            setConfirmation(value);
            setError("");
          }}
          secureTextEntry={!showPassword}
          autoCapitalize="none"
          right={toggleButton}
        />
        {!!error && (
          <Typography accessibilityRole="alert" style={styles.error}>
            {error}
          </Typography>
        )}
        <Button
          title="Set password and sign in"
          onPress={submit}
          disabled={busy}
          busy={busy}
        />
      </Card>
      <Typography variant="caption">
        Use the one-time setup code provided by the business. If you need a new
        code, contact your administrator.
      </Typography>
    </Screen>
  );
}

const styles = StyleSheet.create({
  visibilityButton: { minWidth: 48, minHeight: 50, alignItems: "center", justifyContent: "center" },
  error: { color: "#A52F28", lineHeight: 20 },
});
