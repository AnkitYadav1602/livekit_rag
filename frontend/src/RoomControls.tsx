import { RoomAudioRenderer, useRoomContext } from '@livekit/components-react'
import { useLocalParticipant } from '@livekit/components-react'
import { useCallback } from 'react'
import type { Room } from 'livekit-client'

function MicAndDisconnect({ room, onDisconnected }: { room: Room; onDisconnected: () => void }) {
  const { isMicrophoneEnabled } = useLocalParticipant()
  const muted = !isMicrophoneEnabled

  const toggleMic = useCallback(async () => {
    await room.localParticipant.setMicrophoneEnabled(muted)
  }, [room, muted])

  const disconnect = () => {
    room.disconnect(true)
    onDisconnected()
  }

  return (
    <div className="voice-controls">
      <button type="button" onClick={toggleMic} className="primary">
        {muted ? 'Unmute' : 'Mute'}
      </button>
      <button type="button" onClick={disconnect} className="danger">
        End call
      </button>
    </div>
  )
}

export function RoomControls({ onDisconnected }: { onDisconnected: () => void }) {
  const room = useRoomContext()

  return (
    <>
      <RoomAudioRenderer />
      <MicAndDisconnect room={room} onDisconnected={onDisconnected} />
    </>
  )
}
