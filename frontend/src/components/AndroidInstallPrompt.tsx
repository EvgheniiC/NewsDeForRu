import { useState } from "react";
import { Capacitor } from "@capacitor/core";
import { GOOGLE_PLAY_APP_URL } from "../content/about/projectAbout";
import {
  dismissAndroidInstallPrompt,
  readBrowserAndroidInstallPromptClient,
  shouldShowAndroidInstallPrompt,
} from "../lib/androidInstallPrompt";

const PROMPT_TEXT: string =
  "Скачайте приложение для Android. Срочные новости приходят туда пушем.";

function detectAndroidInstallPrompt(): boolean {
  if (typeof window === "undefined") {
    return false;
  }
  return shouldShowAndroidInstallPrompt(
    readBrowserAndroidInstallPromptClient(
      window.navigator,
      Capacitor.isNativePlatform(),
      window.localStorage,
    ),
  );
}

/** Browser-only Play prompt. The installed app and iPhone use other paths. */
export function AndroidInstallPrompt(): JSX.Element | null {
  const [visible, setVisible] = useState<boolean>(detectAndroidInstallPrompt);

  if (!visible) {
    return null;
  }

  const hide = (): void => {
    try {
      dismissAndroidInstallPrompt(window.localStorage);
    } catch {
      // Private mode can block storage; the prompt still stays hidden for this visit.
    }
    setVisible(false);
  };

  return (
    <aside aria-label="Приложение для Android" className="android-install-prompt">
      <div className="android-install-prompt-body">
        <p>{PROMPT_TEXT}</p>
        <a
          className="android-install-prompt-link"
          href={GOOGLE_PLAY_APP_URL}
          rel="noopener noreferrer"
          target="_blank"
        >
          Скачать в Google Play
        </a>
      </div>
      <button className="android-install-prompt-dismiss" onClick={hide} type="button">
        Скрыть
      </button>
    </aside>
  );
}
