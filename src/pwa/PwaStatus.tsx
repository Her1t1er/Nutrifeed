import { useEffect, useState } from 'react';
import { RefreshCw, WifiOff } from 'lucide-react';
import { useRegisterSW } from 'virtual:pwa-register/react';
import { Button } from '../components/ui/Button';
import { useI18n } from '../i18n/I18nContext';

/** Offline notice and "new version available" prompt for the installed / cached app. */
export function PwaStatus() {
  const { t } = useI18n();
  const [online, setOnline] = useState(() => navigator.onLine);
  const { needRefresh: [needRefresh, setNeedRefresh], updateServiceWorker } = useRegisterSW({
    onRegisteredSW(_url, reg) {
      // Look for a new version every hour while the app stays open.
      if (reg) setInterval(() => { void reg.update(); }, 60 * 60 * 1000);
    },
  });

  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener('online', on);
    window.addEventListener('offline', off);
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off); };
  }, []);

  return (
    <>
      {!online && (
        <div className="pwa-offline" role="status"><WifiOff size={18} aria-hidden /> {t('pwa.offline')}</div>
      )}
      {needRefresh && (
        <div className="pwa-update" role="alert">
          <span><RefreshCw size={18} aria-hidden /> {t('pwa.updateAvailable')}</span>
          <div className="row-actions">
            <Button size="sm" onClick={() => void updateServiceWorker(true)}>{t('pwa.updateNow')}</Button>
            <Button size="sm" variant="ghost" onClick={() => setNeedRefresh(false)}>{t('pwa.later')}</Button>
          </div>
        </div>
      )}
    </>
  );
}
