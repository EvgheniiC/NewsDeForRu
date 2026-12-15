import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { GOOGLE_PLAY_APP_URL } from "../content/about/projectAbout";
import { ProfileMenu } from "./ProfileMenu";

const nativeState = vi.hoisted(() => ({ native: false }));

vi.mock("@capacitor/core", () => ({
  Capacitor: {
    isNativePlatform: (): boolean => nativeState.native,
    getPlatform: (): string => (nativeState.native ? "android" : "web"),
  },
}));

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    initializing: false,
    user: null,
    logout: async (): Promise<void> => {},
  }),
}));

vi.mock("../hooks/useAppVersion", () => ({
  useAppVersion: (): string => "1.2.45",
}));

function renderMenu(): void {
  render(
    <MemoryRouter>
      <ProfileMenu />
    </MemoryRouter>,
  );
}

beforeEach((): void => {
  nativeState.native = false;
});

afterEach((): void => {
  cleanup();
});

test("ProfileMenu keeps a quiet Play link outside the installed app", (): void => {
  renderMenu();
  fireEvent.click(screen.getByRole("button", { name: "Меню" }));

  const playLink: HTMLAnchorElement = screen.getByRole("menuitem", {
    name: "Приложение для Android",
  });
  expect(playLink.getAttribute("href")).toBe(GOOGLE_PLAY_APP_URL);
  expect(playLink.getAttribute("target")).toBe("_blank");
});

test("ProfileMenu hides the Play link inside the installed app", (): void => {
  nativeState.native = true;
  renderMenu();
  fireEvent.click(screen.getByRole("button", { name: "Меню" }));

  expect(screen.queryByRole("menuitem", { name: "Приложение для Android" })).toBeNull();
  expect(screen.getByRole("menuitem", { name: "О проекте" })).toBeTruthy();
});
