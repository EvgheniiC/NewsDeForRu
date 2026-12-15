import { expect, test } from "vitest";

import {
  ANDROID_INSTALL_PROMPT_DISMISS_KEY,
  dismissAndroidInstallPrompt,
  isAndroidInstallPromptDismissed,
  shouldShowAndroidInstallPrompt,
  type AndroidInstallPromptClient,
} from "./androidInstallPrompt";

const ANDROID_CHROME: string =
  "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36";
const IPHONE_SAFARI: string =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1";
const DESKTOP_CHROME: string =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36";

function client(overrides: Partial<AndroidInstallPromptClient>): AndroidInstallPromptClient {
  return {
    userAgent: ANDROID_CHROME,
    platform: "Linux armv8l",
    maxTouchPoints: 5,
    isNativeApp: false,
    dismissed: false,
    ...overrides,
  };
}

test("shouldShowAndroidInstallPrompt offers Play on desktop and Android", (): void => {
  expect(shouldShowAndroidInstallPrompt(client({}))).toBe(true);
  expect(
    shouldShowAndroidInstallPrompt(
      client({ userAgent: DESKTOP_CHROME, platform: "Win32", maxTouchPoints: 0 }),
    ),
  ).toBe(true);
});

test("shouldShowAndroidInstallPrompt stays hidden on iPhone, the installed app, and after dismiss", (): void => {
  expect(
    shouldShowAndroidInstallPrompt(
      client({ userAgent: IPHONE_SAFARI, platform: "iPhone", maxTouchPoints: 5 }),
    ),
  ).toBe(false);
  expect(shouldShowAndroidInstallPrompt(client({ isNativeApp: true }))).toBe(false);
  expect(shouldShowAndroidInstallPrompt(client({ dismissed: true }))).toBe(false);
});

test("dismissAndroidInstallPrompt remembers the choice in storage", (): void => {
  const values: Map<string, string> = new Map();
  const storage: Pick<Storage, "getItem" | "setItem"> = {
    getItem: (key: string): string | null => values.get(key) ?? null,
    setItem: (key: string, value: string): void => {
      values.set(key, value);
    },
  };

  expect(isAndroidInstallPromptDismissed(storage)).toBe(false);
  dismissAndroidInstallPrompt(storage);
  expect(values.get(ANDROID_INSTALL_PROMPT_DISMISS_KEY)).toBe("1");
  expect(isAndroidInstallPromptDismissed(storage)).toBe(true);
});
