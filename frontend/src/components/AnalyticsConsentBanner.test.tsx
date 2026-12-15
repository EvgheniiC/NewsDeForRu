import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test } from "vitest";

import { LegalLocaleProvider } from "../context/LegalLocaleContext";
import { AnalyticsConsentBanner } from "./AnalyticsConsentBanner";

function renderBanner(): void {
  render(
    <MemoryRouter>
      <LegalLocaleProvider>
        <AnalyticsConsentBanner />
      </LegalLocaleProvider>
    </MemoryRouter>,
  );
}

beforeEach((): void => {
  localStorage.clear();
});

afterEach((): void => {
  cleanup();
  document.documentElement.style.removeProperty("--consent-bar-height");
});

test("shows a short Russian bar until the reader accepts", (): void => {
  localStorage.setItem("nga_legal_locale", "ru");
  renderBanner();

  expect(screen.getByRole("dialog", { name: "Согласие на аналитику" }).textContent).toContain(
    "Аналитика по желанию",
  );
  expect(screen.getByRole("link", { name: "Подробнее" }).getAttribute("href")).toBe("/privacy");

  fireEvent.click(screen.getByRole("button", { name: "Принять" }));
  expect(screen.queryByRole("dialog", { name: "Согласие на аналитику" })).toBeNull();
});

test("shows the German bar and hides it after decline", (): void => {
  localStorage.setItem("nga_legal_locale", "de");
  renderBanner();

  expect(screen.getByRole("dialog", { name: "Einwilligung zur Nutzungsanalyse" }).textContent).toContain(
    "Optionale Nutzungsanalyse",
  );

  fireEvent.click(screen.getByRole("button", { name: "Ablehnen" }));
  expect(screen.queryByRole("dialog", { name: "Einwilligung zur Nutzungsanalyse" })).toBeNull();
});
