import { centered } from '../theme/layout.js';
import { radius, sizes } from '../theme/tokens.js';
import { Icon } from './Icon.js';
import type { IconName } from './icons.js';

interface IconButtonProps {
  icon: IconName;
  background: string;
  onTap: () => void;
}

export function IconButton({ icon, background, onTap }: IconButtonProps) {
  return (
    <view
      bindtap={onTap}
      style={{ ...centered, width: sizes.iconButton, height: sizes.iconButton, borderRadius: radius.pill, backgroundColor: background }}
    >
      <Icon name={icon} />
    </view>
  );
}
