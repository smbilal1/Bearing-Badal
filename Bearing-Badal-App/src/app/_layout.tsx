import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { theme } from "@/theme/tokens";
import { DemoProvider, useDemo, demoEnabled } from "@/features/demo/provider";

function Navigation() {
  const { signedIn } = useDemo();
  return (
    <Stack
      screenOptions={{
        headerShown: false,
        contentStyle: { backgroundColor: theme.colors.background },
      }}
    >
      <Stack.Protected guard={!signedIn}>
        <Stack.Screen name="login" />
        <Stack.Screen name="activate" />
      </Stack.Protected>
      <Stack.Protected guard={demoEnabled && signedIn}>
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="bearing/[id]" />
        <Stack.Screen name="request/[id]" />
      </Stack.Protected>
    </Stack>
  );
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <StatusBar style="dark" />
      <DemoProvider>
        <Navigation />
      </DemoProvider>
    </SafeAreaProvider>
  );
}
