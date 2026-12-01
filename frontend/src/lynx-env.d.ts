export {};

declare global {
  const __API_URL__: string;
  const __API_TOKEN__: string;
}

declare module '@lynx-js/types' {
  interface IntrinsicElements {
    /** Elemento nativo definido en android/.../ui/CameraPreviewUI.kt. */
    'camera-preview': import('@lynx-js/types').StandardProps;
  }
}
