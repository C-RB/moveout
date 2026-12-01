import type { CSSProperties } from '@lynx-js/types';

import { Icon } from '../../components/Icon.js';
import { centered } from '../../theme/layout.js';
import { colors, radius } from '../../theme/tokens.js';

const circle: CSSProperties = {
  ...centered,
  width: '24px',
  height: '24px',
  borderRadius: radius.pill,
  backgroundColor: colors.accent,
};

export function CheckMark() {
  return (
    <view style={circle}>
      <Icon name="checkDark" size={14} />
    </view>
  );
}
