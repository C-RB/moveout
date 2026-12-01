import { PrivacyBanner } from './PrivacyBanner.js';
import { CameraFraming } from './CameraFraming.js';
import { useExercise } from '../exercises/useExercise.js';
import { ScreenIntro } from '../../components/ScreenIntro.js';
import { Button } from '../../components/Button.js';
import { Callout } from '../../components/Callout.js';
import { Body, Footer, Screen } from '../../components/Screen.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { useNavigation } from '../../navigation/Navigator.js';

export function PreparationScreen({ exerciseId }: { exerciseId: string }) {
  const { push } = useNavigation();
  const state = useExercise(exerciseId);

  if (state.status !== 'ready') return <Screen><StatusMessage text="Cargando…" /></Screen>;

  return (
    <Screen>
      <Body>
        <ScreenIntro eyebrow="Prepárate para Activar tu Cuerpo" title={state.data.name} />
        <Callout
          icon="house"
          title="¿Cómo colocar tu dispositivo?"
          text="Apoya tu teléfono contra un objeto estable a la altura de tu cintura (unos 0.8 metros del suelo). Da tres pasos hacia atrás para que quepas completo en el encuadre."
        />
        <CameraFraming />
        <PrivacyBanner />
      </Body>
      <Footer>
        <Button label="¡Todo listo, comenzar!" onTap={() => push({ name: 'pauseCountdown', exerciseId })} />
      </Footer>
    </Screen>
  );
}
