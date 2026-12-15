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

function setUserAgent(userAgent: string): void {
  Object.defineProperty(window.navigator, "userAgent", {
    configurable: true,
    value: userAgent,
  });
}

beforeEach((): void => {
  nativeState.native = false;
  window.localStorage.clear();
  setUserAgent(ANDROID_CHROME);
});

afterEach((): void => {
  cleanup();
});

test("AndroidInstallPrompt links to Play and can be dismissed", (): void => {
  render(<AndroidInstallPrompt />);

  expect(screen.getByText(/Срочные новости приходят пушем/)).toBeTruthy();
  const playLink: HTMLAnchorElement = screen.getByRole("link", { name: "Скачать в Google Play" });
  expect(playLink.getAttribute("href")).toBe(GOOGLE_PLAY_APP_URL);

  fireEvent.click(screen.getByRole("button", { name: "Скрыть" }));

  expect(screen.queryByRole("link", { name: "Скачать в Google Play" })).toBeNull();
  expect(window.localStorage.getItem(ANDROID_INSTALL_PROMPT_DISMISS_KEY)).toBe("1");
});

test("AndroidInstallPrompt stays hidden on desktop and inside the installed app", (): void => {
  setUserAgent(DESKTOP_CHROME);
  const { unmount } = render(<AndroidInstallPrompt />);
  expect(screen.queryByRole("link", { name: "Скачать в Google Play" })).toBeNull();
  unmount();

  setUserAgent(ANDROID_CHROME);
  nativeState.native = true;
  render(<AndroidInstallPrompt />);
  expect(screen.queryByRole("link", { name: "Скачать в Google Play" })).toBeNull();
});
