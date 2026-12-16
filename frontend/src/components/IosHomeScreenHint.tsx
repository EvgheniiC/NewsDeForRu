import { useState } from "react";
import { Capacitor } from "@capacitor/core";
import {
  dismissIosHomeScreenHint,
  iosHomeScreenHintKind,
  readBrowserIosHomeScreenClient,
  type IosHomeScreenHintKind,
} from "../lib/iosHomeScreenHint";

const SAFARI_HINT: string =
  "Приложения в App Store нет. В Safari сначала нажмите три полоски, потом «Поделиться» (Teilen), потом «На экран Домой» (Zum Home-Bildschirm). Пушей срочных новостей здесь нет, лента та же, что на сайте.";
const OTHER_BROWSER_HINT: string =
  "Приложения в App Store нет. Откройте сайт в Safari и сначала нажмите три полоски, потом «Поделиться» (Teilen), потом «На экран Домой» (Zum Home-Bildschirm). Пушей срочных новостей здесь нет, лента та же, что на сайте.";

function detectIosHomeScreenHint(): IosHomeScreenHintKind | null {
  if (typeof window === "undefined") {
    return null;
  }
  const displayModeStandalone: boolean =
    typeof window.matchMedia === "function" &&
    window.matchMedia("(display-mode: standalone)").matches;
  return iosHomeScreenHintKind(
    readBrowserIosHomeScreenClient(
      window.navigator,
      displayModeStandalone,
      Capacitor.isNativePlatform(),
      window.localStorage,
    ),
  );
}

export function IosHomeScreenHint(): JSX.Element | null {
  const [kind, setKind] = useState<IosHomeScreenHintKind | null>(detectIosHomeScreenHint);

  if (kind === null) {
    return null;
  }

  const hide = (): void => {
    try {
      dismissIosHomeScreenHint(window.localStorage);
    } catch {
      // Private mode can block storage; the hint still stays hidden for this visit.
    }
    setKind(null);
  };

  return (
    <aside aria-label="Ярлык на экран iPhone" className="ios-home-hint">
      <p>{kind === "safari" ? SAFARI_HINT : OTHER_BROWSER_HINT}</p>
      <button className="ios-home-hint-dismiss" onClick={hide} type="button">
        Скрыть
      </button>
    </aside>
  );
}
