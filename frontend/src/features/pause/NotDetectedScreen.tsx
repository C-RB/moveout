import { Button } from '../../components/Button.js';
import { Callout } from '../../components/Callout.js';
import { Header } from '../../components/Header.js';
import { Footer, Screen, Body } from '../../components/Screen.js';
import { useNavigation } from '../../navigation/Navigator.js';

export function NotDetectedScreen({ exerciseId }: { exerciseId: string }) {
  const { back, push } = useNavigation();
  return (
    <Screen>
      <Header title="No te detectamos" onBack={back} />
      <Body>
        <Callout
          title="¿Qué pudo pasar?"
          text="Verifica que haya buena luz y que tu cuerpo completo quepa en el encuadre. Un fallo técnico no cuenta como pausa incumplida."
        />
      </Body>
      <Footer>
        <Button label="Reintentar" onTap={back} />
        <Button label="Continuar sin cámara" variant="secondary" onTap={() => push({ name: 'pauseManual', exerciseId })} />
      </Footer>
    </Screen>
  );
}
