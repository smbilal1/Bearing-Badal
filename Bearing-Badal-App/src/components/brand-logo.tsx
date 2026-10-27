import { StyleSheet, Text, View } from "react-native";
import { theme } from "@/theme/tokens";

// The same shared B and stacked word shape used on the sign-in screen.
export function BrandLogo() {
  return (
    <View accessible accessibilityLabel="Bearing Badal" style={styles.logo}>
      <Text accessible={false} style={styles.initial}>B</Text>
      <View style={styles.words}>
        <Text accessible={false} style={styles.word}>earing</Text>
        <Text accessible={false} style={styles.word}>adal</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  logo: { flexDirection: "row", alignItems: "center", alignSelf: "flex-start" },
  initial: { fontFamily: "DynaPuff_700Bold", color: theme.colors.primary, fontSize: 59, lineHeight: 64, letterSpacing: -0.7, includeFontPadding: false },
  words: { marginLeft: -2, marginTop: -3 },
  word: { fontFamily: "DynaPuff_600SemiBold", color: "#17191D", fontSize: 24, lineHeight: 22, letterSpacing: -0.5, includeFontPadding: false },
});
