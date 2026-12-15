import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { GOOGLE_PLAY_APP_URL } from "../content/about/projectAbout";
import { ANDROID_INSTALL_PROMPT_DISMISS_KEY } from "../lib/androidInstallPrompt";
import { AndroidInstallPrompt } from "./AndroidInstallPrompt";

const nativeState = vi.hoisted(() => ({ native: false }));

vi.mock("@capacitor/core", () => ({
  Capacitor: {
    isNativePlatform: (): boolean => nativeState.native,
    getPlatform: (): string => (nativeState.native ? "android" : "web"),
  },
}));

const ANDROID_CHROME: string =
  "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36";
const DESKTOP_CHROME: string =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36";

const IPHONE_SAFARI: string =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1";

function setNavigator(userAgent: string, platform: string, maxTouchPoints: number): void {
  Object.defineProperty(window.navigator, "userAgent", {
    configurable: true,
    value: userAgent,
  });
  Object.defineProperty(window.navigator, "platform", {
    configurable: true,
    value: platform,
  });
  Object.defineProperty(window.navigator, "maxTouchPoints", {
    configurable: true,
    value: maxTouchPoints,
  });
}

beforeEach((): void => {
  nativeState.native = false;
  window.localStorage.clear();
  setNavigator(ANDROID_CHROME, "Linux armv8l", 5);
});

afterEach((): void => {
  cleanup();
});

test("AndroidInstallPrompt links to Play and can be dismissed", (): void => {
  render(<AndroidInstallPrompt />);

  expect(screen.getByText(/Скачайте приложение для Android/)).toBeTruthy();
  const playLink: HTMLAnchorElement = screen.getByRole("link", { name: "Скачать в Google Play" });
  expect(playLink.getAttribute("href")).toBe(GOOGLE_PLAY_APP_URL);

  fireEvent.click(screen.getByRole("button", { name: "Скрыть" }));

  expect(screen.queryByRole("link", { name: "Скачать в Google Play" })).toBeNull();
  expect(window.localStorage.getItem(ANDROID_INSTALL_PROMPT_DISMISS_KEY)).toBe("1");
});

test("AndroidInstallPrompt shows on desktop and stays hidden on iPhone and inside the app", (): void => {
  setNavigator(DESKTOP_CHROME, "Win32", 0);
  const { unmount } = render(<AndroidInstallPrompt />);
  expect(screen.getByRole("link", { name: "Скачать в Google Play" })).toBeTruthy();
  unmount();

  setNavigator(IPHONE_SAFARI, "iPhone", 5);
  const iphoneView = render(<AndroidInstallPrompt />);
  expect(screen.queryByRole("link", { name: "Скачать в Google Play" })).toBeNull();
  iphoneView.unmount();

  setNavigator(ANDROID_CHROME, "Linux armv8l", 5);
  nativeState.native = true;
  render(<AndroidInstallPrompt />);
  expect(screen.queryByRole("link", { name: "Скачать в Google Play" })).toBeNull();
});
