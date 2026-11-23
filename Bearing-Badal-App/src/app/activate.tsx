import { useState } from "react";
import { Button } from "@/components/button";
import { Card } from "@/components/card";
import { Field } from "@/components/field";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { demoEnabled, useDemo } from "@/features/demo/provider";
import { ApiError } from "@/features/auth/api";
import { useAuth } from "@/features/auth/provider";
import { goBack } from "@/navigation/back";
export default function ActivateScreen() {
  const { signIn } = useDemo();
  const auth = useAuth();
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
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
      if (demoEnabled) {
        if (
          email.trim().toLowerCase() !== "demo@bearingbadal.com" ||
          code.trim().toUpperCase() !== "DEMO-SETUP"
        ) {
          throw new Error("Check your email and setup code, then try again.");
        }
        signIn();
      } else {
        await auth.activate(email, code, password);
      }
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
          onChangeText={setEmail}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="email-address"
          autoComplete="email"
        />
        <Field
          label="Setup code"
          value={code}
          onChangeText={setCode}
          autoCapitalize="characters"
          autoCorrect={false}
        />
        <Field
          label="New password"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          autoCapitalize="none"
        />
        <Field
          label="Confirm password"
          value={confirmation}
          onChangeText={setConfirmation}
          secureTextEntry
          autoCapitalize="none"
        />
        {!!error && <Typography accessibilityRole="alert">{error}</Typography>}
        <Button
          title="Set password and sign in"
          onPress={submit}
          disabled={busy}
          busy={busy}
        />
      </Card>
      <Typography variant="caption">
        Use the one-time setup code provided by the business. If you need a
        new code, contact your administrator.
      </Typography>
    </Screen>
  );
}
