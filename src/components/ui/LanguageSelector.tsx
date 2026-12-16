import { Languages } from 'lucide-react';
import { authService } from '../../api/services';
import { useI18n } from '../../i18n/I18nContext';
import type { Lang } from '../../types';

const OPTIONS: { value: Lang; short: string; label: string }[] = [
  { value: 'en', short: 'EN', label: 'English' },
  { value: 'rw', short: 'RW', label: 'Kinyarwanda' },
];

/** Segmented toggle — both languages visible at once, so no hunting through a menu. */
export function LanguageSelector({ compact = false }: { compact?: boolean }) {
  const { lang, setLang, t } = useI18n();
  return (
    <div className="lang-switch" role="group" aria-label={t('common.language')}>
      {!compact && <Languages size={18} aria-hidden className="lang-icon" />}
      {OPTIONS.map((o) => (
        <button key={o.value} type="button" className={lang === o.value ? 'active' : ''} aria-pressed={lang === o.value} onClick={() => { setLang(o.value); void authService.setLanguage(o.value).catch(() => undefined); }} title={o.label} lang={o.value}>
          {compact ? o.short : o.label}
        </button>
      ))}
    </div>
  );
}
