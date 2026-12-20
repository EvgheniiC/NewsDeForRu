import { expect, test } from "@playwright/test";
import { installApiMock } from "./fixtures/apiMock";

test.describe("end-to-end", () => {
  test("мобильная карточка полностью показывает кнопку раскрытия", async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 568 });
    const subtitleText: string =
      "Согласно данным Eurostat, население Германии на 1 января выросло; длинная вводка после иллюстрации должна оставаться читаемой и не обрезаться посередине предложения без многоточия.";
    await installApiMock(page, {
      title: "Очень длинный заголовок новости, который занимает сразу несколько строк на мобильном экране",
      subtitle: subtitleText,
    });
    await page.goto("/");

    const button = page.getByRole("button", { name: "Раскрыть" }).first();
    const subtitle = page.getByText(subtitleText);
    await expect(button).toBeVisible();
    await expect(subtitle).toBeVisible();

    const fitsInsideCard: boolean = await button.evaluate((element: HTMLElement): boolean => {
      const buttonRect: DOMRect = element.getBoundingClientRect();
      const card: HTMLElement | null = element.closest(".news-card");
      if (card === null) {
        return false;
      }
      const cardRect: DOMRect = card.getBoundingClientRect();
      return (
        buttonRect.top >= cardRect.top &&
        buttonRect.left >= cardRect.left &&
        buttonRect.right <= cardRect.right &&
        buttonRect.bottom <= cardRect.bottom
      );
    });
    expect(fitsInsideCard).toBe(true);

    const subtitleLayout: { fitsInsideCard: boolean; notParentClipped: boolean } = await subtitle.evaluate(
      (element: HTMLElement): { fitsInsideCard: boolean; notParentClipped: boolean } => {
        const subtitleRect: DOMRect = element.getBoundingClientRect();
        const card: HTMLElement | null = element.closest(".news-card");
        const body: HTMLElement | null = element.closest(".news-card-body-immersive");
        if (card === null) {
          return { fitsInsideCard: false, notParentClipped: false };
        }
        const cardRect: DOMRect = card.getBoundingClientRect();
        const fitsInsideCard: boolean =
          subtitleRect.bottom <= cardRect.bottom && element.scrollHeight <= element.clientHeight + 1;
        const bodyHeight: number = body?.clientHeight ?? 0;
        const notParentClipped: boolean = bodyHeight === 0 || element.scrollHeight <= bodyHeight + 1;
        return { fitsInsideCard, notParentClipped };
      }
    );
    expect(subtitleLayout.fitsInsideCard).toBe(true);
    expect(subtitleLayout.notParentClipped).toBe(true);
  });

  test("на планшете в портрете лента прокручивается вниз", async ({ page }) => {
    await page.setViewportSize({ width: 800, height: 1100 });
    const subtitleText: string =
      "Длинная вводка для проверки прокрутки на планшете в вертикальной ориентации. ".repeat(24);
    await installApiMock(page, { subtitle: subtitleText });
    await page.goto("/");

    await expect(page.getByRole("heading", { name: "Новости простыми словами" })).toBeVisible();
    await expect(page.getByText("E2E Test News").first()).toBeVisible();

    const feedScroll: { overflowY: string; overscrollBehaviorY: string } = await page
      .locator(".tiktok-feed-scroll")
      .evaluate((element: HTMLElement): { overflowY: string; overscrollBehaviorY: string } => {
        const style: CSSStyleDeclaration = getComputedStyle(element);
        return { overflowY: style.overflowY, overscrollBehaviorY: style.overscrollBehaviorY };
      });
    expect(feedScroll.overflowY).toBe("visible");
    expect(feedScroll.overscrollBehaviorY).toBe("auto");

    const pageCanScroll: boolean = await page.evaluate((): boolean => {
      return document.documentElement.scrollHeight > window.innerHeight + 40;
    });
    expect(pageCanScroll).toBe(true);

    await page.evaluate((): void => {
      window.scrollTo(0, document.documentElement.scrollHeight);
    });
    const scrolledY: number = await page.evaluate((): number => window.scrollY);
    expect(scrolledY).toBeGreaterThan(40);

    await expect(page.getByRole("button", { name: "Раскрыть" }).first()).toBeVisible();
  });

  test("прямая ссылка на новость → назад в ленту", async ({ page }) => {
    await installApiMock(page);
    await page.goto("/news/1");

    await expect(page.getByRole("heading", { name: "E2E Test News" })).toBeVisible();
    await page.getByRole("button", { name: "← Лента" }).click();

    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("heading", { name: "Новости простыми словами" })).toBeVisible();
    await expect(page.getByText("E2E Test News").first()).toBeVisible();
  });

  test("лента → раскрытие в карточке → вход → модерация (Publish)", async ({ page }) => {
    await installApiMock(page);
    await page.goto("/");

    await expect(page.getByRole("heading", { name: "Новости простыми словами" })).toBeVisible();
    await expect(page.getByText("E2E Test News").first()).toBeVisible();
    await expect(page.getByText("Загрузка ленты…")).not.toBeVisible({ timeout: 15_000 });

    await page.getByRole("button", { name: "Раскрыть" }).first().click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("heading", { name: "Что это значит с разных сторон" })).toBeVisible();
    await expect(page.getByText("тестовый текст перспективы 2.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Свернуть" }).first()).toBeVisible();

    await page.getByRole("button", { name: "Меню" }).click();
    await page.getByRole("menuitem", { name: "Войти" }).click();
    await expect(page.getByRole("heading", { name: "Аккаунт" })).toBeVisible();
    await page.getByLabel(/Email для входа/i).fill("e2e@test.local");
    await page.getByLabel(/Пароль для входа/i).fill("e2e-secret");
    await page.getByRole("button", { name: "Войти" }).click();

    await page.getByRole("button", { name: "Меню аккаунта" }).click();
    await expect(page.getByRole("menuitem", { name: "Модерация" })).toBeVisible({ timeout: 15_000 });
    await page.getByRole("menuitem", { name: "Модерация" }).click();

    await expect(page.getByRole("heading", { name: "Модерация" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Publish" })).toBeVisible();

    await page.getByRole("button", { name: "Publish" }).click();
    await expect(page.getByText("Очередь пуста.")).toBeVisible();
  });
});
