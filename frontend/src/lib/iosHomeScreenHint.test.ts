import { expect, test } from "vitest";

import {
  IOS_HOME_HINT_DISMISS_KEY,
  dismissIosHomeScreenHint,
  iosHomeScreenHintKind,
  isIosHomeScreenHintDismissed,
  type IosHomeScreenClient,
} from "./iosHomeScreenHint";

const IPHONE_SAFARI: string =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1";
const IPHONE_CHROME: string =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/126.0.6478.153 Mobile/15E148 Safari/604.1";
const IPHONE_IN_APP: string =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148";
const IPAD_SAFARI: string =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15";

function client(overrides: Partial<IosHomeScreenClient>): IosHomeScreenClient {
  return {
    userAgent: IPHONE_SAFARI,
    platform: "iPhone",
    maxTouchPoints: 5,
    navigatorStandalone: false,
    displayModeStandalone: false,
    isNativeApp: false,
    dismissed: false,
    ...overrides,
  };
}

test("iosHomeScreenHintKind explains the Safari steps on iPhone Safari", (): void => {
  expect(iosHomeScreenHintKind(client({}))).toBe("safari");
});

test("iosHomeScreenHintKind asks other iPhone browsers to open Safari", (): void => {
  expect(iosHomeScreenHintKind(client({ userAgent: IPHONE_CHROME }))).toBe("open-in-safari");
  expect(iosHomeScreenHintKind(client({ userAgent: IPHONE_IN_APP }))).toBe("open-in-safari");
});

test("iosHomeScreenHintKind treats iPadOS desktop user agent as Safari", (): void => {
  expect(
    iosHomeScreenHintKind(
      client({ userAgent: IPAD_SAFARI, platform: "MacIntel", maxTouchPoints: 5 }),
    ),
  ).toBe("safari");
});

test("iosHomeScreenHintKind stays hidden on desktop, Android, and an existing shortcut", (): void => {
  expect(
    iosHomeScreenHintKind(
      client({ userAgent: IPAD_SAFARI, platform: "MacIntel", maxTouchPoints: 0 }),
    ),
  ).toBeNull();
  expect(
    iosHomeScreenHintKind(
      client({
        userAgent: "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0.0.0 Mobile Safari/537.36",
        platform: "Linux armv8l",
        maxTouchPoints: 5,
      }),
    ),
  ).toBeNull();
  expect(iosHomeScreenHintKind(client({ navigatorStandalone: true }))).toBeNull();
  expect(iosHomeScreenHintKind(client({ displayModeStandalone: true }))).toBeNull();
  expect(iosHomeScreenHintKind(client({ isNativeApp: true }))).toBeNull();
  expect(iosHomeScreenHintKind(client({ dismissed: true }))).toBeNull();
});

test("dismissIosHomeScreenHint remembers the choice in storage", (): void => {
  const values: Map<string, string> = new Map();
  const storage: Pick<Storage, "getItem" | "setItem"> = {
    getItem: (key: string): string | null => values.get(key) ?? null,
    setItem: (key: string, value: string): void => {
      values.set(key, value);
    },
  };

  expect(isIosHomeScreenHintDismissed(storage)).toBe(false);
  dismissIosHomeScreenHint(storage);
  expect(values.get(IOS_HOME_HINT_DISMISS_KEY)).toBe("1");
  expect(isIosHomeScreenHintDismissed(storage)).toBe(true);
});
