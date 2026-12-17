/**
 * Runs the active food recognition model on the device (TensorFlow.js) when the backend says the model
 * runs in the browser. The scores are sent with the photo; the backend checks them against the active model
 * and turns them into suggestions that the parent confirms. Nutrition is only calculated from confirmed foods.
 *
 * Everything here is best effort: if the model cannot be downloaded or run (old phone, no network, timeout),
 * the photo is uploaded without scores and the parent picks the foods from the list.
 */
import type { GraphModel } from '@tensorflow/tfjs-converter';
import { http } from '../api/http';

export interface ActiveModelInfo {
  available: boolean;
  runtime: 'browser' | 'server' | null;
  model_version: string | null;
  is_mock: boolean;
  task_type: string | null;
  class_labels: string[];
  input_size: number | null;
  preprocessing: 'raw_rgb_0_255' | 'mobilenet_v2' | string | null;
  multi_label_threshold: number | null;
  model_url: string | null;
}

export interface ClientPredictions { model_version: string; scores: number[] }

type Tf = typeof import('@tensorflow/tfjs-core');
interface Loaded { tf: Tf; model: GraphModel; info: ActiveModelInfo }

const INFO_TTL_MS = 5 * 60 * 1000;
// Large photos are first scaled down on a canvas (cheap), then resized to the model input with TensorFlow's
// bilinear resize, like tf.image.resize in the Keras training pipeline.
const MAX_SIDE_BEFORE_RESIZE = 512;

let infoCache: { at: number; value: Promise<ActiveModelInfo> } | null = null;
let loaded: { url: string; promise: Promise<Loaded> } | null = null;

function modelInfo(): Promise<ActiveModelInfo> {
  if (!infoCache || Date.now() - infoCache.at > INFO_TTL_MS) {
    const value = http<ActiveModelInfo>('/ai/model');
    value.catch(() => { infoCache = null; });
    infoCache = { at: Date.now(), value };
  }
  return infoCache.value;
}

async function loadTf(): Promise<{ tf: Tf; loadGraphModel: typeof import('@tensorflow/tfjs-converter').loadGraphModel }> {
  const [tf, converter] = await Promise.all([
    import('@tensorflow/tfjs-core'),
    import('@tensorflow/tfjs-converter'),
    import('@tensorflow/tfjs-backend-cpu'),
    import('@tensorflow/tfjs-backend-webgl'),
  ]);
  await tf.ready(); // picks WebGL when the device supports it, otherwise the CPU backend
  return { tf, loadGraphModel: converter.loadGraphModel };
}

/** Downloads (once) the model the backend says is active, if it runs in the browser. */
async function ensureModel(): Promise<Loaded | null> {
  const info = await modelInfo();
  if (!info.available || info.runtime !== 'browser' || !info.model_url || !info.model_version) return null;
  const url = info.model_url;
  if (!loaded || loaded.url !== url) {
    const promise = (async () => {
      const { tf, loadGraphModel } = await loadTf();
      const model = await loadGraphModel(url); // served by the app itself; cached by the service worker
      return { tf, model, info };
    })();
    promise.catch(() => { if (loaded?.promise === promise) loaded = null; });
    if (loaded) void loaded.promise.then((l) => l.model.dispose()).catch(() => undefined);
    loaded = { url, promise };
  }
  return loaded.promise;
}

/** Starts downloading the model early (e.g. when the analyze page opens). Errors are ignored here. */
export function warmUpFoodModel(): void {
  void ensureModel().catch(() => undefined);
}

async function decode(file: Blob): Promise<ImageBitmap | HTMLImageElement> {
  try {
    return await createImageBitmap(file, { imageOrientation: 'from-image' });
  } catch {
    const url = URL.createObjectURL(file);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      return img;
    } finally {
      URL.revokeObjectURL(url);
    }
  }
}

async function scoresFor({ tf, model, info }: Loaded, file: Blob): Promise<number[]> {
  const source = await decode(file);
  const w = source.width, h = source.height;
  const scale = Math.min(1, MAX_SIDE_BEFORE_RESIZE / Math.max(w, h));
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, Math.round(w * scale));
  canvas.height = Math.max(1, Math.round(h * scale));
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('canvas unavailable');
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
  if ('close' in source) source.close();

  const size = info.input_size ?? 224;
  const output = tf.tidy(() => {
    const pixels = tf.cast(tf.browser.fromPixels(canvas, 3), 'float32');
    // No crop or padding: the whole photo is resized to size x size.
    let x: import('@tensorflow/tfjs-core').Tensor = tf.image.resizeBilinear(pixels, [size, size], false, true);
    if (info.preprocessing === 'mobilenet_v2') x = tf.sub(tf.div(x, 127.5), 1);
    return model.predict(tf.expandDims(x, 0)) as import('@tensorflow/tfjs-core').Tensor;
  });
  try {
    const values = Array.from(await output.data());
    if (values.length !== info.class_labels.length) throw new Error('model output does not match its labels');
    return values;
  } finally {
    output.dispose();
  }
}

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('timeout')), ms);
    promise.then((v) => { clearTimeout(timer); resolve(v); }, (e) => { clearTimeout(timer); reject(e); });
  });
}

/**
 * Scores the photo on the device. Returns null when the active model does not run in the browser or
 * when it could not run in time; the upload then goes ahead without scores.
 */
export async function recognizeOnDevice(file: Blob, timeoutMs = 45_000): Promise<ClientPredictions | null> {
  try {
    return await withTimeout((async () => {
      const ready = await ensureModel();
      if (!ready) return null;
      const scores = await scoresFor(ready, file);
      return { model_version: ready.info.model_version!, scores };
    })(), timeoutMs);
  } catch (err) {
    console.warn('On-device food recognition did not run:', err);
    return null;
  }
}
