import type { CSSProperties } from '@lynx-js/types';

import type { StreakSummary } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Badge } from '../../components/Badge.js';
import { Card } from '../../components/Card.js';
import { Icon } from '../../components/Icon.js';
import { centered, column, row, spaceBetween } from '../../theme/layout.js';
import { borderWidth, colors, radius, spacing } from '../../theme/tokens.js';

const WEEK_DAYS = ['L', 'M', 'M', 'J', 'V', 'S', 'D'];
const dayBox: CSSProperties = {
  ...centered,
  width: '18px',
  height: '18px',
  borderRadius: radius.small,
  borderWidth: borderWidth.thin,
};

const dayColumn: CSSProperties = { ...column, alignItems: 'center', gap: spacing.sm };

const title: CSSProperties = { ...row, gap: spacing.sm };

function DayCheck({ day, done }: { day: string; done: boolean }) {
  return (
    <view style={dayColumn}>
      <AppText variant="caption" color={colors.textMuted}>{day}</AppText>
      <view
        style={{
          ...dayBox,
          borderColor: done ? colors.accent : colors.control,
          backgroundColor: done ? colors.accent : colors.surface,
        }}
      >
        {done && <Icon name="checkDark" size={12} />}
      </view>
    </view>
  );
}

export function StreakCard({ streak }: { streak: StreakSummary }) {
  return (
    <Card>
      <view style={spaceBetween}>
        <view style={title}>
          <Icon name="flame" size={18} />
          <AppText variant="bodyStrong">Racha activa: {streak.days} días</AppText>
        </view>
        {streak.forgivenessAvailable && <Badge label="Perdón de un día" tone="purple" />}
      </view>
      <AppText variant="caption" color={colors.textMuted}>
        {'Un día de descanso no reinicia tu racha.\nConstancia, no culpa.'}
      </AppText>
      <view style={spaceBetween}>
        {WEEK_DAYS.map((day, index) => (
          <DayCheck key={index} day={day} done={streak.week[index] === true} />
        ))}
      </view>
    </Card>
  );
}
