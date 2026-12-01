import type { CSSProperties } from '@lynx-js/types';

import { AppText } from '../../components/AppText.js';
import { centered } from '../../theme/layout.js';
import { colors, radius, spacing } from '../../theme/tokens.js';
import { framingPhoto } from './framingPhoto.js';

const badge: CSSProperties = {
  position: 'absolute',
  left: spacing.md,
  top: spacing.md,
  paddingLeft: spacing.sm,
  paddingRight: spacing.sm,
  paddingTop: spacing.xs,
  paddingBottom: spacing.xs,
  borderRadius: radius.small,
  backgroundColor: colors.surface,
};

const guide: CSSProperties = {
  ...centered,
  position: 'absolute',
  left: '50%',
  top: '20px',
  marginLeft: '-60px',
  width: '120px',
  height: '180px',
  borderRadius: radius.medium,
  borderWidth: '2px',
  borderStyle: 'dashed',
  borderColor: colors.accent,
};

export function CameraFraming() {
  return (
    <view style={{ height: '220px', borderRadius: radius.large, overflow: 'hidden' }}>
      <image src={framingPhoto} mode="aspectFill" style={{ width: '100%', height: '220px' }} />
      <view style={badge}>
        <AppText variant="label" color={colors.textPrimary}>CÁMARA ACTIVA</AppText>
      </view>
      <view style={guide}>
        <AppText variant="label" color={colors.accent}>ENCUADRA AQUÍ</AppText>
      </view>
    </view>
  );
}
