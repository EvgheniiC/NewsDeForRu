import { useLegalLocale } from "../hooks/useLegalLocale";

interface LegalLanguageSwitchProps {
  readonly compact?: boolean;
}

export function LegalLanguageSwitch({ compact = false }: LegalLanguageSwitchProps): JSX.Element {
  const [locale, setLocale] = useLegalLocale();
  const deLabel: string = compact ? "DE" : "Deutsch";
  const ruLabel: string = compact ? "RU" : "Русский";

  return (
    <div aria-label="Sprache / язык" className="legal-lang-switch" role="group">
      <button
        aria-pressed={locale === "de"}
        className={locale === "de" ? "legal-lang-active" : undefined}
        onClick={() => setLocale("de")}
        type="button"
      >
        {deLabel}
      </button>
      <button
        aria-pressed={locale === "ru"}
        className={locale === "ru" ? "legal-lang-active" : undefined}
        onClick={() => setLocale("ru")}
        type="button"
      >
        {ruLabel}
      </button>
    </div>
  );
}
