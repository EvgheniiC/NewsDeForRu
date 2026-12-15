import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useLegalLocale } from "../hooks/useLegalLocale";
import {
  denyAnalyticsConsent,
  getAnalyticsConsent,
  grantAnalyticsConsent,
  subscribeAnalyticsConsent,
} from "../lib/analyticsConsent";
import type { LegalLocale } from "../lib/legalLocale";
import { LegalLanguageSwitch } from "./LegalLanguageSwitch";

interface ConsentCopy {
  readonly body: string;
  readonly accept: string;
  readonly decline: string;
  readonly privacy: string;
}

const COPY: Record<LegalLocale, ConsentCopy> = {
  de: {
    body: "Optionale Nutzungsanalyse: pseudonyme Ereignisse an unseren Server in Deutschland. Lesen auch ohne Zustimmung.",
    accept: "Akzeptieren",
    decline: "Ablehnen",
    privacy: "Datenschutz",
  },
  ru: {
    body: "Аналитика по желанию: псевдонимные события на сервер в Германии. Лента работает и без согласия.",
    accept: "Принять",
    decline: "Отклонить",
    privacy: "Подробнее",
  },
};

const CONSENT_BAR_HEIGHT_VAR: string = "--consent-bar-height";

export function AnalyticsConsentBanner(): JSX.Element | null {
  const bannerRef = useRef<HTMLElement | null>(null);
  const [pending, setPending] = useState<boolean>(getAnalyticsConsent() === null);
  const [locale] = useLegalLocale();
  const text: ConsentCopy = COPY[locale];

  useEffect(() => {
    return subscribeAnalyticsConsent(() => {
      setPending(getAnalyticsConsent() === null);
    });
  }, []);

  useEffect(() => {
    const node: HTMLElement | null = bannerRef.current;
    if (node === null) {
      return;
    }
    const applyHeight = (): void => {
      document.documentElement.style.setProperty(CONSENT_BAR_HEIGHT_VAR, `${node.offsetHeight}px`);
    };
    applyHeight();
    if (typeof ResizeObserver === "undefined") {
      return () => {
        document.documentElement.style.removeProperty(CONSENT_BAR_HEIGHT_VAR);
      };
    }
    const observer: ResizeObserver = new ResizeObserver(applyHeight);
    observer.observe(node);
    return () => {
      observer.disconnect();
      document.documentElement.style.removeProperty(CONSENT_BAR_HEIGHT_VAR);
    };
  }, [locale, pending]);

  if (!pending) {
    return null;
  }

  return (
    <aside
      ref={bannerRef}
      aria-label={locale === "de" ? "Einwilligung zur Nutzungsanalyse" : "Согласие на аналитику"}
      className="consent-banner"
      role="dialog"
    >
      <p className="consent-banner-text">{text.body}</p>
      <div className="consent-banner-actions">
        <LegalLanguageSwitch compact />
        <button className="consent-banner-accept" onClick={grantAnalyticsConsent} type="button">
          {text.accept}
        </button>
        <button className="consent-banner-decline" onClick={denyAnalyticsConsent} type="button">
          {text.decline}
        </button>
        <Link className="consent-banner-link" to="/privacy">
          {text.privacy}
        </Link>
      </div>
    </aside>
  );
}
