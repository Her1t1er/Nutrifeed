import { useEffect, useState, useSyncExternalStore } from 'react';
import { Download, Share } from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Modal } from '../components/ui/Modal';
import { useI18n } from '../i18n/I18nContext';
import { useToast } from '../context/ToastContext';
import { installState, isIOS, isStandalone } from './install';

/**
 * "Install app" button. Shown only when installing is possible: on Chrome/Edge/Android after the browser
 * offers it, and on iPhone/iPad Safari (where it explains Share → Add to Home Screen). Hidden inside the installed app.
 */
export function InstallButton({ size = 'sm', variant = 'secondary', block }: {
  size?: 'sm' | 'md' | 'lg'; variant?: 'primary' | 'secondary' | 'ghost'; block?: boolean;
}) {
  const { t } = useI18n();
  const { notify } = useToast();
  const canPrompt = useSyncExternalStore(installState.subscribe, installState.canPrompt, () => false);
  const [standalone, setStandalone] = useState(isStandalone);
  const [iosHelp, setIosHelp] = useState(false);
  const ios = isIOS();

  useEffect(() => {
    const mq = window.matchMedia?.('(display-mode: standalone)');
    const onChange = () => setStandalone(isStandalone());
    mq?.addEventListener?.('change', onChange);
    return () => mq?.removeEventListener?.('change', onChange);
  }, []);

  if (standalone || (!canPrompt && !ios)) return null;

  const onClick = async () => {
    if (ios) { setIosHelp(true); return; }
    if (await installState.prompt()) notify(t('pwa.installed'));
  };

  return (
    <>
      <Button size={size} variant={variant} block={block} icon={<Download size={18} aria-hidden />} onClick={onClick}>
        {t('pwa.install')}
      </Button>
      <Modal open={iosHelp} title={t('pwa.installTitle')} onClose={() => setIosHelp(false)} closeLabel={t('common.close')}>
        <ol className="ios-steps">
          <li><Share size={18} aria-hidden /> {t('pwa.iosStep1')}</li>
          <li><Download size={18} aria-hidden /> {t('pwa.iosStep2')}</li>
        </ol>
      </Modal>
    </>
  );
}
