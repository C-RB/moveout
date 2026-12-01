import { useEffect, useRef } from '@lynx-js/react';

/** Nombre del evento que envía la Activity al pulsar "atrás". */
const BACK_EVENT = 'moveout:back';

/** Conecta el botón "atrás" de Android con la navegación; sin módulo nativo no hace nada. */
export function useAndroidBack(canGoBack: boolean, goBack: () => void): void {
  const goBackRef = useRef(goBack);
  goBackRef.current = goBack;

  useEffect(() => {
    NativeModules.NavigationModule?.setCanGoBack(canGoBack);
  }, [canGoBack]);

  useEffect(() => {
    const emitter = lynx.getJSModule('GlobalEventEmitter');
    const handleBack = () => goBackRef.current();
    emitter.addListener(BACK_EVENT, handleBack);
    return () => emitter.removeListener(BACK_EVENT, handleBack);
  }, []);
}
