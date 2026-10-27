import { Tabs } from "expo-router";
import { StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { theme } from "@/theme/tokens";
import { Icon } from "@/components/icon";

function TabMark({
  kind,
  focused,
}: {
  kind: "search" | "requests" | "account";
  focused: boolean;
}) {
  return (
    <View
      accessible={false}
      style={[styles.iconArea, focused && styles.activeIcon]}
    >
      <Icon name={kind} size={22} color={focused ? theme.colors.primary : theme.colors.muted} />
    </View>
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
          height: 76 + insets.bottom,
          paddingTop: 9,
          paddingBottom: insets.bottom + 9,
          backgroundColor: theme.colors.surface,
          borderTopColor: theme.colors.border,
        },
        tabBarLabelStyle: { fontSize: 11, fontFamily: theme.fonts.semibold, marginTop: 4 },
        sceneStyle: { backgroundColor: theme.colors.background },
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: "Search",
          tabBarIcon: ({ focused }) => <TabMark kind="search" focused={focused} />,
        }}
      />
      <Tabs.Screen
        name="requests"
        options={{
          title: "My Requests",
          tabBarIcon: ({ focused }) => <TabMark kind="requests" focused={focused} />,
        }}
      />
      <Tabs.Screen
        name="account"
        options={{
          title: "Account",
          tabBarIcon: ({ focused }) => <TabMark kind="account" focused={focused} />,
        }}
      />
    </Tabs>
  );
}

const styles = StyleSheet.create({
  iconArea: { width: 48, height: 32, alignItems: "center", justifyContent: "center", borderRadius: 12 },
  activeIcon: { backgroundColor: theme.colors.primarySoft },
});
