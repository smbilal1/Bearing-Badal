import type { ConfigContext, ExpoConfig } from "expo/config";

type AppEnvironment = "development" | "staging" | "production";

export default ({ config }: ConfigContext): ExpoConfig => {
  const environment = process.env.APP_ENV ?? "development";
  if (!["development", "staging", "production"].includes(environment)) {
    throw new Error("APP_ENV must be development, staging or production.");
  }
  const appEnvironment = environment as AppEnvironment;
  if (
    appEnvironment !== "development" &&
    process.env.EXPO_PUBLIC_DEMO_MODE === "true"
  ) {
    throw new Error("Demo preview is restricted to development builds.");
  }
  const suffix = appEnvironment === "production" ? "" : `.${appEnvironment}`;
  const identifier = `${process.env.APP_ID_PREFIX ?? "com.prismify.bearingbadal"}${suffix}`;
  const apiUrl = process.env.EXPO_PUBLIC_API_URL;
  if (apiUrl) {
    const url = new URL(apiUrl);
    if (
      url.username ||
      url.password ||
      !["http:", "https:"].includes(url.protocol)
    ) {
      throw new Error(
        "EXPO_PUBLIC_API_URL must be an HTTP(S) origin without credentials.",
      );
    }
    if (url.pathname !== "/" || url.search || url.hash) {
      throw new Error(
        "EXPO_PUBLIC_API_URL must be an origin, without /api/v1 or other paths.",
      );
    }
    if (appEnvironment !== "development" && url.protocol !== "https:") {
      throw new Error("Staging and production API URLs must use HTTPS.");
    }
  }
  if (appEnvironment !== "development" && !apiUrl) {
    throw new Error(
      "Set EXPO_PUBLIC_API_URL for staging and production builds.",
    );
  }

  return {
    ...config,
    name:
      appEnvironment === "production"
        ? "Bearing Badal"
        : `Bearing Badal (${appEnvironment})`,
    slug: "bearing-badal-app",
    version: "0.1.0",
    scheme: `bearing-badal${appEnvironment === "production" ? "" : `-${appEnvironment}`}`,
    icon: "./assets/icon.png",
    userInterfaceStyle: "light",
    ios: {
      bundleIdentifier: identifier,
      supportsTablet: true,
      infoPlist:
        appEnvironment === "development"
          ? { NSAppTransportSecurity: { NSAllowsLocalNetworking: true } }
          : {},
    },
    android: {
      package: identifier,
      adaptiveIcon: {
        foregroundImage: "./assets/android-icon-foreground.png",
        backgroundColor: "#EEF2F6",
      },
    },
    plugins: [
      "expo-router",
      "expo-status-bar",
      "expo-secure-store",
      [
        "expo-build-properties",
        {
          android: { usesCleartextTraffic: appEnvironment === "development" },
          ...(process.env.IOS_SCENE_SUPPORT === "true"
            ? { ios: { enableSceneSupport: true } }
            : {}),
        },
      ],
    ],
    experiments: { typedRoutes: true },
  };
};
