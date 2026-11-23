import type { components } from "../api/generated";

export type TokenPair = components["schemas"]["TokenPairOut"];
export type CustomerProfile = components["schemas"]["CustomerMeOut"];
export type CustomerLoginInput = components["schemas"]["CustomerLoginIn"];
export type SetPasswordInput = components["schemas"]["SetPasswordIn"];
export type AppConfig = components["schemas"]["AppConfigOut"];
export type SignupInput = components["schemas"]["SignupIn"];
export type VerifyEmailInput = components["schemas"]["VerifyEmailIn"];
export type ResendCodeInput = components["schemas"]["ResendCodeIn"];

export type ApiErrorBody = {
  code: string;
  message: string;
};
