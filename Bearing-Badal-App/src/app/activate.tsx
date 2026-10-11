import { useState } from "react";
import { router } from "expo-router";
import { Button } from "@/components/button";
import { Card } from "@/components/card";
import { Field } from "@/components/field";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { demoEnabled, useDemo } from "@/features/demo/provider";
export default function ActivateScreen() {
  const { signIn } = useDemo();
  const [username, setUsername] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState("");
  function submit() {
    if (
      username.trim() !== "demo.customer" ||
      code.trim().toUpperCase() !== "DEMO-SETUP"
    ) {
      setError("Use demo.customer and setup code DEMO-SETUP.");
      return;
    }
    if (password.length < 10 || password.length > 128) {
      setError("Choose a password between 10 and 128 characters.");
      return;
    }
    if (password !== confirmation) {
      setError("Your passwords do not match.");
      return;
    }
    setPassword("");
    setConfirmation("");
    signIn();
  }
  return (
    <Screen>
      <Button
        title="Back to sign in"
        secondary
        onPress={() => router.replace("/login")}
      />
      <Typography variant="eyebrow">FIRST LOGIN / PASSWORD RESET</Typography>
      <Typography variant="title">Make it yours.</Typography>
      <Typography variant="caption">
        Choose a password using the setup code provided by the business.
      </Typography>
      <Card>
        <Field
          label="Username"
          value={username}
          onChangeText={setUsername}
          autoCapitalize="none"
          autoCorrect={false}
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
          title="Set password and enter demo"
          onPress={submit}
          disabled={!demoEnabled}
        />
      </Card>
      {demoEnabled && (
        <Typography variant="caption">
          Demo username: demo.customer · Code: DEMO-SETUP. This previews
          activation only; no password is saved or sent.
        </Typography>
      )}
    </Screen>
  );
}
