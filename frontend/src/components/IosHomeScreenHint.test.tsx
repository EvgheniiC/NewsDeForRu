import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { IosHomeScreenHint } from "./IosHomeScreenHint";

vi.mock("@capacitor/core", () => ({
  Capacitor: {
    isNativePlatform: (): boolean => false,
    getPlatform: (): string => "web",
  },
}));

const IPHONE_SAFARI: string =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1";

afterEach((): void => {
  cleanup();
  window.localStorage.clear();
});

test("IosHomeScreenHint explains the home-screen shortcut and that there is no App Store app", (): void => {
  Object.defineProperty(window.navigator, "userAgent", {
    configurable: true,
    value: IPHONE_SAFARI,
  });
  Object.defineProperty(window.navigator, "platform", {
    configurable: true,
    value: "iPhone",
  });
  Object.defineProperty(window.navigator, "maxTouchPoints", {
    configurable: true,
    value: 5,
  });

  render(<IosHomeScreenHint />);

  expect(screen.getByText(/Приложения в App Store нет/)).toBeTruthy();
  expect(screen.getByText(/три полоски/)).toBeTruthy();
  expect(screen.getByText(/«Поделиться» \(Teilen\)/)).toBeTruthy();
  expect(screen.getByText(/«На экран Домой» \(Zum Home-Bildschirm\)/)).toBeTruthy();
  expect(screen.getByText(/Пушей срочных новостей здесь нет/)).toBeTruthy();
  expect(screen.queryByRole("link", { name: /App Store|Google Play|Скачать/ })).toBeNull();
});
