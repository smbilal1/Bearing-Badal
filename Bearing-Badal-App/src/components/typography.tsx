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
  base: { color: theme.colors.ink, fontFamily: theme.fonts.regular },
  title: {
    fontSize: 32,
    lineHeight: 40,
    fontFamily: theme.fonts.bold,
    letterSpacing: -0.8,
  },
  heading: { fontSize: 20, lineHeight: 28, fontFamily: theme.fonts.semibold },
  body: { fontSize: 16, lineHeight: 25 },
  caption: { fontSize: 14, lineHeight: 22, color: theme.colors.muted },
  eyebrow: {
    fontSize: 12,
    lineHeight: 18,
    fontFamily: theme.fonts.bold,
    letterSpacing: 1.6,
    color: theme.colors.primary,
  },
});
