import type { ReactNode } from 'react';
import { Logo } from '../../components/ui/Logo';
import { LanguageSelector } from '../../components/ui/LanguageSelector';
import { DemoBanner } from '../../components/ui/DemoBanner';
import { MealPlate } from '../../components/food/FoodIllustration';
import { useI18n } from '../../i18n/I18nContext';

export function AuthLayout({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  return (
    <div className="auth-page">
      <DemoBanner />
      <div className="auth-grid">
        <aside className="auth-side" aria-hidden>
          <Logo light />
          <div className="auth-side-art">
            <MealPlate foods={['ibijumba', 'ibishyimbo', 'dodo']} size={260} />
          </div>
          <h2>{t('auth.sideTitle')}</h2>
          <p>{t('auth.sideBody')}</p>
        </aside>
        <main id="main" className="auth-main">
          <div className="auth-top">
            <span className="auth-mobile-logo"><Logo /></span>
            <LanguageSelector compact />
          </div>
          <div className="auth-card">{children}</div>
        </main>
      </div>
    </div>
  );
}
