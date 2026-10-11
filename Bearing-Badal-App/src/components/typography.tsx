import { StyleSheet, Text, type TextProps } from "react-native";

import { theme } from "@/theme/tokens";

type Variant = "title" | "heading" | "body" | "caption" | "eyebrow";

export function Typography({
  variant = "body",
  style,
  ...props
}: TextProps & { variant?: Variant }) {
  return (
    <Text
      accessibilityRole={
        variant === "title" || variant === "heading" ? "header" : undefined
      }
      {...props}
      style={[styles.base, styles[variant], style]}
    />
  );
}

const styles = StyleSheet.create({
  base: { color: theme.colors.ink },
  title: {
    fontSize: 32,
    lineHeight: 40,
    fontWeight: "700",
    letterSpacing: -0.8,
  },
  heading: { fontSize: 20, lineHeight: 28, fontWeight: "600" },
  body: { fontSize: 16, lineHeight: 25 },
  caption: { fontSize: 14, lineHeight: 22, color: theme.colors.muted },
  eyebrow: {
    fontSize: 12,
    lineHeight: 18,
    fontWeight: "700",
    letterSpacing: 1.6,
    color: theme.colors.primary,
  },
});
