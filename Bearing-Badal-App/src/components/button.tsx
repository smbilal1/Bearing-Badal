import { ActivityIndicator, Pressable, StyleSheet, Text } from "react-native";
import { theme } from "@/theme/tokens";
import { Icon, type IconName } from "./icon";
export function Button({
  title,
  onPress,
  disabled = false,
  busy = false,
  secondary = false,
  icon,
}: {
  title: string;
  onPress: () => void;
  disabled?: boolean;
  busy?: boolean;
  secondary?: boolean;
  icon?: IconName;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={title}
      accessibilityState={{ disabled: disabled || busy, busy }}
      onPress={onPress}
      disabled={disabled || busy}
      style={({ pressed }) => [
        styles.button,
        secondary && styles.secondary,
        (disabled || busy) && styles.disabled,
        pressed && styles.pressed,
      ]}
    >
      {busy && (
        <ActivityIndicator color={secondary ? theme.colors.primary : "#fff"} />
      )}
      <Text style={[styles.label, secondary && styles.secondaryLabel]}>
        {title}
      </Text>
      {icon && <Icon name={icon} size={19} color={secondary ? theme.colors.primary : "#fff"} />}
    </Pressable>
  );
}
const styles = StyleSheet.create({
  button: {
    minHeight: 52,
    padding: 14,
    borderRadius: 17,
    backgroundColor: theme.colors.primary,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 10,
  },
  secondary: { backgroundColor: theme.colors.primarySoft },
  disabled: { opacity: 0.5 },
  pressed: { opacity: 0.8 },
  label: {
    color: "#fff",
    fontSize: 16,
    fontFamily: theme.fonts.semibold,
    textAlign: "center",
  },
  secondaryLabel: { color: theme.colors.primary },
});
