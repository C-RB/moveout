import type { AsyncState } from '../hooks/useAsync.js';
import { Header } from './Header.js';
import { Screen } from './Screen.js';
import { StatusMessage } from './StatusMessage.js';

interface LoadStatusScreenProps {
  state: AsyncState<unknown>;
  title?: string;
  onBack?: () => void;
}

export function LoadStatusScreen({ state, title, onBack }: LoadStatusScreenProps) {
  return (
    <Screen>
      {title && <Header title={title} onBack={onBack} />}
      <StatusMessage text={state.status === 'error' ? state.message : 'Cargando…'} />
    </Screen>
  );
}
