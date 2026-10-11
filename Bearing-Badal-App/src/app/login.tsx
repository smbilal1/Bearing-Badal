import { useState } from "react";
import { router } from "expo-router";
import { Button } from "@/components/button";
import { Card } from "@/components/card";
import { Field } from "@/components/field";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { demoEnabled, useDemo } from "@/features/demo/provider";
export default function LoginScreen() {
  const { signIn } = useDemo();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  function submit() {
    if (username.trim() !== "demo.customer" || password !== "demo-password") {
      setError("Use the demo username and password shown below.");
      return;
    }
    setPassword("");
    signIn();
  }
  return (
    <Screen>
      <Typography variant="eyebrow">BEARING BADAL / CUSTOMER ACCESS</Typography>
      <Typography variant="title">Welcome back.</Typography>
      <Typography variant="caption">
        Your next bearing is a few taps away.
      </Typography>
      <Card>
        <Typography variant="heading">Sign in</Typography>
        <Field
          label="Username"
          value={username}
          onChangeText={setUsername}
          autoCapitalize="none"
          autoCorrect={false}
        />
        <Field
          label="Password"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          autoCapitalize="none"
          onSubmitEditing={demoEnabled ? submit : undefined}
        />
        {!!error && <Typography accessibilityRole="alert">{error}</Typography>}
        <Button
          title={demoEnabled ? "Sign in to demo" : "Sign in"}
          onPress={submit}
          disabled={!demoEnabled}
        />
        <Button
          title="First time? Set your password"
          secondary
          onPress={() => router.push("/activate")}
        />
      </Card>
      {demoEnabled ? (
        <Card>
          <Typography variant="heading">Try the customer experience</Typography>
          <Typography variant="caption">
            Username: demo.customer{"\n"}Password: demo-password
          </Typography>
          <Button title="Explore demo" secondary onPress={signIn} />
          <Typography variant="caption">
            Use sample credentials only. Demo requests reset when you reload or
            sign out.
          </Typography>
        </Card>
      ) : (
        <Typography variant="caption">
          Customer access is not connected yet. Contact the business for account
          assistance.
        </Typography>
      )}
    </Screen>
  );
}
