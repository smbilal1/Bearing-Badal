import { StyleSheet, TextInput, View, type TextInputProps } from "react-native";
import { theme } from "@/theme/tokens";
import { Typography } from "./typography";
export function Field({
  label,
  error,
  ...props
}: TextInputProps & { label: string; error?: string }) {
  return (
    <View style={styles.field}>
      <Typography variant="caption" style={styles.label}>
        {label}
      </Typography>
      <TextInput
        accessibilityLabel={label}
        placeholderTextColor={theme.colors.muted}
        {...props}
        style={[styles.input, props.style]}
      />
      {!!error && (
        <Typography accessibilityRole="alert" style={styles.error}>
          {error}
        </Typography>
      )}
    </View>
  );
}
const styles = StyleSheet.create({
  field: { gap: 6 },
  label: { fontWeight: "600", color: theme.colors.ink },
  input: {
    minHeight: 52,
    padding: 14,
    fontSize: 16,
    fontFamily: theme.fonts.regular,
    color: theme.colors.ink,
    backgroundColor: theme.colors.surface,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: 12,
  },
  error: { color: "#9C3028", fontSize: 14 },
});
