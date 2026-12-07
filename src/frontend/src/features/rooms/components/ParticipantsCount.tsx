import { useTranslation } from 'react-i18next'
import { Text } from '@/primitives'
import { useParticipantsCount } from '../hooks/useParticipantsCount'

/**
 * Tells how many people are already in the call. Mounted only while the
 * pre-join form is shown, so polling stops once the user leaves it.
 * Renders nothing while the count is unknown.
 */
export const ParticipantsCount = ({ roomId }: { roomId: string }) => {
  const { t } = useTranslation('rooms', { keyPrefix: 'join.participantsCount' })
  const count = useParticipantsCount(roomId)

  if (count === null) return null

  return (
    <Text
      variant="note"
      role="status"
      aria-live="polite"
      margin={false}
      centered
    >
      {count === 0 ? t('empty') : t('present', { count })}
    </Text>
  )
}
