import Svg, { Circle, Path } from "react-native-svg";
import { View } from "react-native";
import { theme } from "@/theme/tokens";

const paths = {
  search: "M21 21l-4.4-4.4",
  filters: "M4 5h16 M4 12h16 M4 19h16 M8 3v4 M16 10v4 M10 17v4",
  eye: "M2 12s3-7 10-7 10 7 10 7-3 7-10 7S2 12 2 12z",
  "eye-off": "M3 3l18 18 M10.6 5.1A12 12 0 0 1 12 5c7 0 10 7 10 7a18 18 0 0 1-3 4 M6.5 6.5A20 20 0 0 0 2 12s3 7 10 7a12 12 0 0 0 5.5-1.5",
  requests: "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6z M14 2v6h6 M8 12h8 M8 16h6",
  account: "M20 21v-2a7 7 0 0 0-14 0v2",
  "arrow-right": "M4 12h16 M13 5l7 7-7 7",
  "arrow-left": "M20 12H4 M11 5l-7 7 7 7",
  "chevron-right": "M9 5l7 7-7 7",
  close: "M6 6l12 12 M18 6L6 18",
  check: "M5 12l4 4L19 6",
  "log-out": "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4 M16 17l5-5-5-5 M21 12H9",
  refresh: "M20 7a8 8 0 1 0 1 8 M20 3v5h-5",
  help: "M9.1 9a3 3 0 0 1 5.8 1c0 2-3 2-3 4 M12 17h.01",
  mail: "M3 5h18v14H3z M3 5l9 8 9-8",
  building: "M4 21V3h12v18 M16 9h4v12 M2 21h20 M8 7h4 M8 11h4 M8 15h4 M9 21v-3h2v3",
} as const;

export type IconName = keyof typeof paths;

export function Icon({ name, size = 22, color = theme.colors.ink }: {
  name: IconName;
  size?: number;
  color?: string;
}) {
  return (
    <View accessible={false} accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ width: size, height: size }}>
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
      {name === "search" && <Circle cx="10.5" cy="10.5" r="7" />}
      {name === "account" && <Circle cx="13" cy="7" r="4" />}
      {name === "help" && <Circle cx="12" cy="12" r="10" />}
      {name === "eye" && <Circle cx="12" cy="12" r="3" />}
      <Path d={paths[name]} />
    </Svg>
    </View>
  );
}
