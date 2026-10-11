import { StyleSheet, View } from "react-native";
import { theme } from "@/theme/tokens";
import { Typography } from "./typography";
export function Status({ value }: { value: string }) {
  return (
    <View style={[styles.badge, value === "Quoted" && styles.quoted]}>
      <Typography variant="caption" style={styles.text}>
        {value}
      </Typography>
    </View>
  );
}
const styles = StyleSheet.create({
  badge: {
    alignSelf: "flex-start",
    borderRadius: 8,
    paddingHorizontal: 10,
    paddingVertical: 4,
    backgroundColor: theme.colors.primarySoft,
  },
  quoted: { backgroundColor: theme.colors.accentSoft },
  text: { color: theme.colors.ink, fontWeight: "600", fontSize: 12 },
});
