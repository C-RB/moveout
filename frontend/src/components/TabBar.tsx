import type { CSSProperties } from '@lynx-js/types';
import { borderWidth, colors, radius, sizes, spacing } from '../theme/tokens.js';
import { centered, column, row } from '../theme/layout.js';
import { AppText } from './AppText.js';
import { tabIcons } from './tabIcons.js';

const item: CSSProperties = { ...column, width: '64px', alignItems: 'center', gap: '2px' };

const iconCircle: CSSProperties = { ...centered, width: sizes.chip, height: sizes.chip, borderRadius: radius.pill };

const bar: CSSProperties = {
  ...row,
  justifyContent: 'space-around',
  paddingTop: spacing.sm,
  paddingBottom: spacing.sm,
  borderTopWidth: borderWidth.thin,
  borderTopColor: colors.border,
  backgroundColor: colors.background,
};

export type TabId = 'home' | 'pauses' | 'rules' | 'achievements' | 'profile';

const tabs: { id: TabId; label: string }[] = [
  { id: 'home', label: 'Inicio' },
  { id: 'pauses', label: 'Pausas' },
  { id: 'rules', label: 'Reglas' },
  { id: 'achievements', label: 'Logros' },
  { id: 'profile', label: 'Perfil' },
];

interface TabBarProps {
  active: TabId;
  onSelect: (tab: TabId) => void;
}

interface TabItemProps {
  id: TabId;
  label: string;
  active: boolean;
  onSelect: (tab: TabId) => void;
}

function TabItem({ id, label, active, onSelect }: TabItemProps) {
  const icon = tabIcons[id];
  return (
    <view bindtap={() => onSelect(id)} style={item}>
      <view style={{ ...iconCircle, backgroundColor: active ? colors.accent : colors.background }}>
        <image src={active ? icon.active : icon.idle} style={{ width: icon.size, height: icon.size }} />
      </view>
      <AppText variant="label" color={active ? colors.accent : colors.textMuted}>{label}</AppText>
    </view>
  );
}

export function TabBar({ active, onSelect }: TabBarProps) {
  return (
    <view style={bar}>
      {tabs.map((tab) => (
        <TabItem key={tab.id} id={tab.id} label={tab.label} active={tab.id === active} onSelect={onSelect} />
      ))}
    </view>
  );
}
