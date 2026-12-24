import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { GOOGLE_PLAY_APP_URL, projectGoalParagraphs } from "../content/about/projectAbout";
import { AboutPage } from "./AboutPage";

afterEach((): void => {
  cleanup();
});

test("AboutPage shows the project goal and the latest updates", (): void => {
  render(<AboutPage />);

  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("О проекте");
  expect(screen.getByRole("heading", { level: 2, name: "Новости проекта" })).toBeTruthy();
  expect(screen.getByText(projectGoalParagraphs[0] ?? "")).toBeTruthy();
  expect(screen.getByText("16 декабря 2026 г. в 20:07")).toBeTruthy();
  expect(screen.getByText("iPhone. Подсказка, как поставить сайт на экран \"Домой\".")).toBeTruthy();
  expect(screen.getByText("20 ноября 2026 г. в 19:00")).toBeTruthy();
  expect(
    screen.getByText(
      "Добавлена \"Моя лента\". После входа можно выбрать темы, и карточки по ним идут первыми.",
    ),
  ).toBeTruthy();
  expect(screen.getByText("18 октября 2026 г. в 19:24")).toBeTruthy();
  expect(
    screen.getByText("Добавили аудиопрослушивание новостей. Слушать можно только после регистрации."),
  ).toBeTruthy();
  expect(screen.getByText("11 октября 2026 г. в 19:15")).toBeTruthy();

  const playLink: HTMLAnchorElement = screen.getByRole("link", { name: "Google Play" });
  expect(playLink.getAttribute("href")).toBe(GOOGLE_PLAY_APP_URL);
  expect(playLink.textContent).toBe("Google Play");

  expect(screen.getByRole("link", { name: "Pexels" }).getAttribute("href")).toBe(
    "https://www.pexels.com",
  );
  expect(screen.getByRole("link", { name: "Unsplash" }).getAttribute("href")).toBe(
    "https://unsplash.com",
  );
  expect(screen.getByRole("link", { name: "Pixabay" }).getAttribute("href")).toBe(
    "https://pixabay.com",
  );
});
