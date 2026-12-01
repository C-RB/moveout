import { centered, fill, row, spaceBetween, surface } from '../theme/layout.js';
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

interface StepperButtonProps {
  symbol: string;
  background: string;
  color: string;
  onTap: () => void;
}

function StepperButton({ symbol, background, color, onTap }: StepperButtonProps) {
  return (
    <view
      bindtap={onTap}
      style={{ ...centered, width: sizes.stepperButton, height: sizes.stepperButton, borderRadius: radius.pill, backgroundColor: background }}
    >
      <AppText variant="heading" color={color}>{symbol}</AppText>
    </view>
  );
}

export function Stepper({ label, value, min = 1, max = 99, step = 1, onChange }: StepperProps) {
  const changeTo = (next: number) => onChange(Math.max(min, Math.min(max, next)));
  return (
    <view style={{ ...surface, ...spaceBetween, gap: spacing.md, padding: spacing.md }}>
      <view style={fill}>
        <AppText variant="bodyStrong">{label}</AppText>
      </view>
      <view style={{ ...row, gap: spacing.md }}>
        <StepperButton symbol="−" background={colors.control} color={colors.textPrimary} onTap={() => changeTo(value - step)} />
        <AppText variant="heading">{value}</AppText>
        <StepperButton symbol="+" background={colors.accent} color={colors.onAccent} onTap={() => changeTo(value + step)} />
      </view>
    </view>
  );
}
