import { useEffect, useRef, useState } from 'react';
import { Camera } from 'lucide-react';
import { Modal } from './ui/Modal';
import { Button } from './ui/Button';
import { Alert } from './ui/States';
import { Spinner } from './ui/Spinner';
import { useI18n } from '../i18n/I18nContext';

/** In-browser camera (desktop/laptop). Phones use the native camera via <input capture>. */
export function CameraCapture({ open, onClose, onCapture }: { open: boolean; onClose: () => void; onCapture: (file: File) => void }) {
  const { t } = useI18n();
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [state, setState] = useState<'starting' | 'ready' | 'error'>('starting');

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setState('starting');
    (async () => {
      try {
        if (!navigator.mediaDevices?.getUserMedia) throw new Error('unsupported');
        const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment', width: { ideal: 1280 } }, audio: false });
        if (cancelled) { stream.getTracks().forEach((tr) => tr.stop()); return; }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => undefined);
        }
        setState('ready');
      } catch {
        if (!cancelled) setState('error');
      }
    })();
    return () => {
      cancelled = true;
      streamRef.current?.getTracks().forEach((tr) => tr.stop());
      streamRef.current = null;
    };
  }, [open]);

  const capture = () => {
    const v = videoRef.current;
    if (!v || !v.videoWidth) return;
    const c = document.createElement('canvas');
    c.width = v.videoWidth;
    c.height = v.videoHeight;
    c.getContext('2d')?.drawImage(v, 0, 0);
    c.toBlob((blob) => {
      if (!blob) return;
      onCapture(new File([blob], `meal-${Date.now()}.jpg`, { type: 'image/jpeg' }));
      onClose();
    }, 'image/jpeg', 0.9);
  };

  return (
    <Modal open={open} title={t('camera.title')} onClose={onClose} closeLabel={t('common.close')}
      footer={<>
        <Button variant="ghost" onClick={onClose}>{t('common.cancel')}</Button>
        <Button onClick={capture} disabled={state !== 'ready'} icon={<Camera size={20} aria-hidden />}>{t('camera.capture')}</Button>
      </>}>
      {state === 'error' ? (
        <Alert kind="error">{t('camera.denied')}</Alert>
      ) : (
        <div className="camera-box">
          <video ref={videoRef} playsInline muted />
          {state === 'starting' && <div className="camera-overlay"><Spinner size={32} /><span>{t('camera.starting')}</span></div>}
          <div className="camera-guide" aria-hidden />
        </div>
      )}
    </Modal>
  );
}
