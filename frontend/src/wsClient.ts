export type WsMessage = {
  event: string;
  payload: Record<string, unknown>;
};

export function createRoomSocket(
  wsBaseUrl: string,
  roomCode: string,
  playerId: string,
  onMessage: (message: WsMessage) => void,
): WebSocket {
  const socket = new WebSocket(`${wsBaseUrl}/ws/${roomCode}/${playerId}`);
  socket.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data) as WsMessage;
      onMessage(data);
    } catch (_err) {
      // Ignore malformed socket payloads.
    }
  };
  return socket;
}
