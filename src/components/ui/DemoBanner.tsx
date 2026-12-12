import { FlaskConical } from 'lucide-react';
import { IS_DEMO_MODE } from '../../api/config';
import { useI18n } from '../../i18n/I18nContext';

export function DemoBanner() {
  const { t } = useI18n();
  if (!IS_DEMO_MODE) return null;
  return (
    <div className="demo-banner" role="note">
      <FlaskConical size={18} aria-hidden />
      <span>{t('common.demoBanner')}</span>
    </div>
  );
}
