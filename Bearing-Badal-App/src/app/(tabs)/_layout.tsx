import { Tabs } from "expo-router";
import { StyleSheet, View, type ColorValue } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { theme } from "@/theme/tokens";

// Small geometric marks keep the foundation independent of icon-font packages.
function TabMark({
  color,
  kind,
}: {
  color: ColorValue;
  kind: "search" | "requests" | "account";
}) {
  return (
    <View
      accessible={false}
      style={[
        styles.mark,
        { borderColor: color },
        kind === "search" && styles.round,
        kind === "requests" && styles.document,
        kind === "account" && styles.person,
      ]}
    />
  );
}

export default function TabLayout() {
  const insets = useSafeAreaInsets();
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: theme.colors.primary,
        tabBarInactiveTintColor: theme.colors.muted,
        tabBarStyle: {
          height: 64 + insets.bottom,
          paddingTop: 6,
          paddingBottom: insets.bottom + 6,
          backgroundColor: theme.colors.surface,
          borderTopColor: theme.colors.border,
        },
        tabBarLabelStyle: { fontSize: 12, fontWeight: "600" },
        sceneStyle: { backgroundColor: theme.colors.background },
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: "Search",
          tabBarIcon: ({ color }) => <TabMark color={color} kind="search" />,
        }}
      />
      <Tabs.Screen
        name="requests"
        options={{
          title: "My Requests",
          tabBarIcon: ({ color }) => <TabMark color={color} kind="requests" />,
        }}
      />
      <Tabs.Screen
        name="account"
        options={{
          title: "Account",
          tabBarIcon: ({ color }) => <TabMark color={color} kind="account" />,
        }}
      />
    </Tabs>
  );
}

const styles = StyleSheet.create({
  mark: { width: 20, height: 20, borderWidth: 2, borderRadius: 4 },
  round: { borderRadius: 10 },
  document: { width: 16, borderRadius: 2 },
  person: { borderRadius: 10, width: 18, height: 18 },
});
