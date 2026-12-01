import type { PoseDetector, PoseFrame, PoseListener, PoseStatus } from './PoseDetector.js';

const POSE_EVENT = 'moveout:pose';

type PoseMessage =
  | { type: 'status'; status: PoseStatus }
  | { type: 'frame'; landmarks: PoseFrame };

interface PoseNativeModule {
  start(): void;
  stop(): void;
}

export function isNativePoseAvailable(): boolean {
  return Boolean(NativeModules.PoseModule);
}

/** Recibe de `PoseModule` (Kotlin) los eventos de MediaPipe. */
export function createNativePoseDetector(): PoseDetector {
  const module = NativeModules.PoseModule as PoseNativeModule;
  const emitter = lynx.getJSModule('GlobalEventEmitter');
  let handler: ((...args: unknown[]) => void) | null = null;

  return {
    async start(listener: PoseListener) {
      handler = (payload) => dispatch(payload, listener);
      emitter.addListener(POSE_EVENT, handler);
      module.start();
    },
    stop() {
      if (handler) emitter.removeListener(POSE_EVENT, handler);
      handler = null;
      module.stop();
    },
  };
}

function dispatch(payload: unknown, listener: PoseListener): void {
  const message = parseMessage(payload);
  if (!message) return;
  if (message.type === 'status') listener.onStatus(message.status);
  else listener.onFrame(message.landmarks);
}

function parseMessage(payload: unknown): PoseMessage | null {
  const raw = Array.isArray(payload) ? payload[0] : payload;
  if (typeof raw !== 'string') return null;
  try {
    return JSON.parse(raw) as PoseMessage;
  } catch {
    return null;
  }
}
