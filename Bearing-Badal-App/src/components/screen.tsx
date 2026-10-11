import type { PropsWithChildren } from "react";
import {
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  StyleSheet,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { theme } from "@/theme/tokens";
import { demoEnabled } from "@/features/demo/provider";
import { Typography } from "./typography";

export function Screen({ children }: PropsWithChildren) {
  return (
    <SafeAreaView style={styles.safeArea} edges={["top", "left", "right"]}>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        <ScrollView
          contentContainerStyle={styles.content}
          keyboardShouldPersistTaps="handled"
        >
          <View style={styles.column}>
            {demoEnabled && (
              <View style={styles.demo}>
                <Typography variant="caption" style={styles.demoText}>
                  DEMO PREVIEW · Sample data · No emails sent
                </Typography>
              </View>
            )}
            {children}
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: { flex: 1, backgroundColor: theme.colors.background },
  content: { flexGrow: 1, padding: theme.spacing.lg },
  column: {
    width: "100%",
    maxWidth: 640,
    alignSelf: "center",
    gap: theme.spacing.lg,
  },
  demo: {
    backgroundColor: theme.colors.accentSoft,
    padding: 10,
    borderRadius: 8,
  },
  demoText: {
    color: theme.colors.accent,
    fontSize: 12,
    fontWeight: "600",
    textAlign: "center",
  },
});
