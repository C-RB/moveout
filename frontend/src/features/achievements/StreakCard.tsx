import type { StreakSummary } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Card } from '../../components/Card.js';
import { Icon } from '../../components/Icon.js';
import { centered, column, row, spaceBetween } from '../../theme/layout.js';
import { colors, radius, spacing } from '../../theme/tokens.js';

const WEEK_DAYS = ['L', 'M', 'M', 'J', 'V', 'S', 'D'];
const BOX_SIZE = '18px';

function ForgivenessBadge() {
  return (
    <view style={{ paddingTop: spacing.xs, paddingBottom: spacing.xs, paddingLeft: spacing.sm, paddingRight: spacing.sm, borderRadius: radius.small, backgroundColor: colors.purpleBackground }}>
      <AppText variant="label" color={colors.purple}>Perdón de un día</AppText>
    </view>
  );
}

function DayCheck({ day, done }: { day: string; done: boolean }) {
  return (
    <view style={{ ...column, alignItems: 'center', gap: spacing.sm }}>
      <AppText variant="caption" color={colors.textMuted}>{day}</AppText>
      <view
        style={{
          ...centered,
          width: BOX_SIZE,
          height: BOX_SIZE,
          borderRadius: radius.small,
          borderWidth: '1px',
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
        <view style={{ ...row, gap: spacing.sm }}>
          <Icon name="flame" size={18} />
          <AppText variant="bodyStrong">Racha activa: {streak.days} días</AppText>
        </view>
        {streak.forgivenessAvailable && <ForgivenessBadge />}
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
