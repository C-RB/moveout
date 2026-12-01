import { centered, row, spaceBetween, surface } from '../theme/layout.js';
import { colors, radius, sizes, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';

interface StepperProps {
  label: string;
  value: number;
  min?: number;
  max?: number;
  step?: number;
  onChange: (value: number) => void;
}

function StepperButton({ symbol, onTap }: { symbol: string; onTap: () => void }) {
  return (
    <view
      bindtap={onTap}
      style={{
        ...centered,
        width: sizes.stepperButton,
        height: sizes.stepperButton,
        borderRadius: radius.pill,
        backgroundColor: colors.accent,
      }}
    >
      <AppText variant="heading" color={colors.onAccent}>{symbol}</AppText>
    </view>
  );
}

export function Stepper({ label, value, min = 1, max = 99, step = 1, onChange }: StepperProps) {
  const changeTo = (next: number) => onChange(Math.max(min, Math.min(max, next)));
  return (
    <view style={{ ...surface, ...spaceBetween, padding: spacing.md }}>
      <AppText variant="caption" color={colors.textPrimary}>{label}</AppText>
      <view style={{ ...row, gap: spacing.md }}>
        <StepperButton symbol="−" onTap={() => changeTo(value - step)} />
        <AppText>{value}</AppText>
        <StepperButton symbol="+" onTap={() => changeTo(value + step)} />
      </view>
    </view>
  );
}
