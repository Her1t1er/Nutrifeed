export const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
export const MAX_BYTES = 10 * 1024 * 1024;
export const MIN_DIMENSION = 200;

export type ImageError = 'type' | 'size' | 'small' | 'read';

export function loadImage(file: Blob): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => { URL.revokeObjectURL(url); resolve(img); };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('read')); };
    img.src = url;
  });
}

/** Validates a selected image and returns a compressed JPEG data URL for preview/storage. */
export async function prepareImage(file: File): Promise<{ ok: true; dataUrl: string } | { ok: false; error: ImageError }> {
  if (!ACCEPTED_TYPES.includes(file.type)) return { ok: false, error: 'type' };
  if (file.size > MAX_BYTES) return { ok: false, error: 'size' };
  let img: HTMLImageElement;
  try { img = await loadImage(file); } catch { return { ok: false, error: 'read' }; }
  if (img.naturalWidth < MIN_DIMENSION || img.naturalHeight < MIN_DIMENSION) return { ok: false, error: 'small' };
  const max = 720;
  const scale = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(img.naturalWidth * scale);
  canvas.height = Math.round(img.naturalHeight * scale);
  const ctx = canvas.getContext('2d');
  if (!ctx) return { ok: false, error: 'read' };
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
  return { ok: true, dataUrl: canvas.toDataURL('image/jpeg', 0.78) };
}

export const prefersNativeCamera = () =>
  typeof window !== 'undefined' && window.matchMedia?.('(pointer: coarse)').matches;
