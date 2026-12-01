import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Footer, Screen } from '../../components/Screen.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { colors, spacing } from '../../theme/tokens.js';
import { centered, fill } from '../../theme/layout.js';

export function CompletedScreen() {
  const { reset } = useNavigation();
  return (
    <Screen>
      <view style={{ ...centered, ...fill, gap: spacing.md, padding: spacing.xl }}>
        <AppText color={colors.accent}>¡Rutina Completada!</AppText>
        <AppText variant="title" align="center">Tu cuerpo te lo agradece</AppText>
        <AppText variant="caption" align="center">
          Has roto el hábito del scroll de manera exitosa. ¡Gran elección saludable!
        </AppText>
      </view>
      <Footer>
        <Button label="Volver a Inicio" onTap={() => reset({ name: 'catalog' })} />
      </Footer>
    </Screen>
  );
}
