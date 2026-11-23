import { ActivityIndicator, StyleSheet, Text, View } from "react-native";
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useFonts } from "expo-font";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { DMSans_400Regular } from "@expo-google-fonts/dm-sans/400Regular";
import { DMSans_500Medium } from "@expo-google-fonts/dm-sans/500Medium";
import { DMSans_600SemiBold } from "@expo-google-fonts/dm-sans/600SemiBold";
import { DMSans_700Bold } from "@expo-google-fonts/dm-sans/700Bold";
import { DMSans_800ExtraBold } from "@expo-google-fonts/dm-sans/800ExtraBold";
import { DynaPuff_600SemiBold } from "@expo-google-fonts/dynapuff/600SemiBold";
import { DynaPuff_700Bold } from "@expo-google-fonts/dynapuff/700Bold";

import { theme } from "@/theme/tokens";
import { Button } from "@/components/button";
import { DemoProvider, useDemo, demoEnabled } from "@/features/demo/provider";
import { AuthProvider, useAuth } from "@/features/auth/provider";

function Navigation() {
  const { signedIn: demoSignedIn } = useDemo();
  const { ready, hasSession, updateRequired, minimumVersion, accessPaused, accessCheckError, recheckAccess, signOut } = useAuth();
  if (!ready) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator color={theme.colors.primary} />
      </View>
    );
  }
  if (updateRequired) {
    return (
      <View style={styles.update}>
        <Text style={styles.updateTitle}>Please update Bearing Badal</Text>
        <Text style={styles.updateBody}>
          Install version {minimumVersion} or newer to continue.
        </Text>
      </View>
    );
  }
  if (accessPaused) {
    return <View style={styles.accessPaused}>
      <ActivityIndicator color={theme.colors.primary} />
      <Text style={styles.updateTitle}>Checking account access</Text>
      <Text style={styles.updateBody}>{accessCheckError || "Your approval period has ended. We’re checking whether your account was approved."}</Text>
      {!!accessCheckError && <Button title="Try again" onPress={() => void recheckAccess()} />}
      {!!accessCheckError && <Button title="Sign out" secondary onPress={() => void signOut()} />}
    </View>;
  }
  const signedIn = hasSession || (demoEnabled && demoSignedIn);
  return (
    <Stack
      screenOptions={{
        headerShown: false,
        animation: "slide_from_right",
        gestureDirection: "horizontal",
        gestureEnabled: true,
        contentStyle: { backgroundColor: theme.colors.background },
      }}
    >
      <Stack.Protected guard={!signedIn}>
        <Stack.Screen name="login" />
        <Stack.Screen name="signup" />
        <Stack.Screen name="activate" />
      </Stack.Protected>
      <Stack.Protected guard={signedIn}>
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="bearing/[id]" />
        <Stack.Screen name="request/[id]" />
      </Stack.Protected>
    </Stack>
  );
}

export default function RootLayout() {
  const [fontsLoaded, fontError] = useFonts({
    DMSans_400Regular,
    DMSans_500Medium,
    DMSans_600SemiBold,
    DMSans_700Bold,
    DMSans_800ExtraBold,
    DynaPuff_600SemiBold,
    DynaPuff_700Bold,
  });

  if (!fontsLoaded && !fontError) return null;

  return (
    <SafeAreaProvider>
      <StatusBar style="dark" />
      <DemoProvider>
        <AuthProvider>
          <Navigation />
        </AuthProvider>
      </DemoProvider>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  loading: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: theme.colors.background,
  },
  update: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    gap: 10,
    padding: 28,
    backgroundColor: theme.colors.background,
  },
  accessPaused: { flex: 1, alignItems: "center", justifyContent: "center", gap: 14, padding: 28, backgroundColor: theme.colors.background },
  updateTitle: {
    color: theme.colors.ink,
    fontSize: 22,
    fontWeight: "700",
    textAlign: "center",
  },
  updateBody: {
    color: theme.colors.muted,
    fontSize: 16,
    lineHeight: 24,
    textAlign: "center",
  },
});
