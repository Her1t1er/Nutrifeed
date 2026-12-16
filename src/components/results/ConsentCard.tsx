import { useEffect, useState } from 'react';
import { ShieldCheck } from 'lucide-react';
import { Card, CardHeader } from '../ui/Card';
import { Alert } from '../ui/States';
import { Button } from '../ui/Button';
import { useI18n } from '../../i18n/I18nContext';
import { useToast } from '../../context/ToastContext';
import { mealFlow } from '../../api/services';
import type { ConsentSummaryDto, ConsentTextDto } from '../../api/backend';

type Status = ConsentSummaryDto['status'];

/**
 * Optional, explicit permission to use this meal photo for improving food recognition.
 * Only the child's owner sees it; nothing is shared unless they tick the attestation and press Allow.
 */
export function ConsentCard({ mealId, initial }: { mealId: string; initial: Status }) {
  const { t, lang } = useI18n();
  const { notify } = useToast();
  const [status, setStatus] = useState<Status>(initial);
  const [text, setText] = useState<ConsentTextDto | null>(null);
  const [attest, setAttest] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState<'allow' | 'decline' | 'withdraw' | null>(null);

  useEffect(() => { mealFlow.consentText().then(setText).catch(() => setText(null)); }, []);

  const run = async (kind: 'allow' | 'decline' | 'withdraw') => {
    setError('');
    if (kind === 'allow' && !attest) { setError(t('consent.errAttest')); return; }
    setBusy(kind);
    try {
      const res = kind === 'withdraw' ? await mealFlow.withdrawConsent(mealId) : await mealFlow.setConsent(mealId, kind === 'allow', kind === 'allow' && attest);
      setStatus(res.status);
      setAttest(false);
      notify(t('consent.saved'));
    } catch {
      setError(t('error.generic'));
    } finally {
      setBusy(null);
    }
  };

  const canAsk = status === 'not_asked' || status === 'declined' || status === 'withdrawn';

  return (
    <Card className="consent-card">
      <CardHeader title={t('consent.title')} icon={<ShieldCheck size={20} aria-hidden />} />
      {status === 'granted' && <Alert kind="success">{t('consent.granted')}</Alert>}
      {status === 'declined' && <p className="muted">{t('consent.declined')}</p>}
      {status === 'withdrawn' && <p className="muted">{t('consent.withdrawn')}</p>}
      {canAsk && <>
        {text && <p className="consent-text" lang={lang}>{lang === 'rw' ? text.rw : text.en}</p>}
        <label className="check-row">
          <input type="checkbox" checked={attest} onChange={(e) => { setAttest(e.target.checked); setError(''); }} />
          <span>{t('consent.attest')}</span>
        </label>
      </>}
      {error && <Alert kind="error">{error}</Alert>}
      <div className="row-actions">
        {canAsk && <Button onClick={() => run('allow')} loading={busy === 'allow'} disabled={!!busy || !text}>{t('consent.allow')}</Button>}
        {status === 'not_asked' && <Button variant="secondary" onClick={() => run('decline')} loading={busy === 'decline'} disabled={!!busy}>{t('consent.decline')}</Button>}
        {status === 'granted' && <Button variant="secondary" onClick={() => run('withdraw')} loading={busy === 'withdraw'} disabled={!!busy}>{t('consent.withdraw')}</Button>}
      </div>
    </Card>
  );
}
