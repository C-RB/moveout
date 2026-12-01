import { createContext, useContext, useState } from '@lynx-js/react';
import type { ReactNode } from '@lynx-js/react';

import type { Route } from './routes.js';
import { useAndroidBack } from './useAndroidBack.js';

interface Navigation {
  route: Route;
  push: (route: Route) => void;
  /** Cambia la pantalla actual sin dejarla en el historial. */
  replace: (route: Route) => void;
  back: () => void;
  reset: (route: Route) => void;
}

const NavigationContext = createContext<Navigation | null>(null);

export function NavigationProvider({ initial, children }: { initial: Route; children: ReactNode }) {
  const [stack, setStack] = useState<Route[]>([initial]);

  const navigation: Navigation = {
    route: stack[stack.length - 1],
    push: (route) => setStack((current) => [...current, route]),
    replace: (route) => setStack((current) => [...current.slice(0, -1), route]),
    back: () => setStack((current) => (current.length > 1 ? current.slice(0, -1) : current)),
    reset: (route) => setStack([route]),
  };

  useAndroidBack(stack.length > 1, navigation.back);

  return <NavigationContext.Provider value={navigation}>{children}</NavigationContext.Provider>;
}

export function useNavigation(): Navigation {
  const navigation = useContext(NavigationContext);
  if (!navigation) throw new Error('useNavigation debe usarse dentro de NavigationProvider');
  return navigation;
}
