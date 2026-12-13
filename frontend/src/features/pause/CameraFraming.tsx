import type { CSSProperties } from '@lynx-js/types';

import { AppText } from '../../components/AppText.js';
import { Badge } from '../../components/Badge.js';
import { centered } from '../../theme/layout.js';
import { colors, radius, spacing } from '../../theme/tokens.js';
import { framingPhoto } from './framingPhoto.js';

const PHOTO_HEIGHT = '220px';

const frame: CSSProperties = { height: PHOTO_HEIGHT, borderRadius: radius.large, overflow: 'hidden' };

const photo: CSSProperties = { width: '100%', height: PHOTO_HEIGHT };

const badgePosition: CSSProperties = { position: 'absolute', left: spacing.md, top: spacing.md };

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
    <view style={frame}>
      <image src={framingPhoto} mode="aspectFill" style={photo} />
      <view style={badgePosition}>
        <Badge label="CÁMARA ACTIVA" tone="solid" />
      </view>
      <view style={guide}>
        <AppText variant="label" color={colors.accent}>ENCUADRA AQUÍ</AppText>
      </view>
    </view>
  );
}
