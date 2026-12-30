/**
 * Realtime event-protocol contract shared between the web client and the gateway.
 *
 * Phase 1: names + room helpers only, as a stub. Payload types and Zod validation schemas are
 * filled in during Phases 4–5 when the WebSocket layer and message flow are built.
 */

export const ClientEvent = {
  ChannelJoin: "channel:join",
  ChannelLeave: "channel:leave",
  DmOpen: "dm:open",
  MessageSend: "message:send",
  TypingStart: "typing:start",
  TypingStop: "typing:stop",
  MessageRead: "message:read",
} as const;

export const ServerEvent = {
  MessageNew: "message:new",
  MessageAck: "message:ack",
  Typing: "typing",
  PresenceUpdate: "presence:update",
  Error: "error",
} as const;

export type ClientEventName = (typeof ClientEvent)[keyof typeof ClientEvent];
export type ServerEventName = (typeof ServerEvent)[keyof typeof ServerEvent];

/** Room naming conventions (kept identical on client and server). */
export const room = {
  channel: (channelId: string) => `channel:${channelId}`,
  dm: (conversationId: string) => `dm:${conversationId}`,
  user: (userId: string) => `user:${userId}`,
} as const;
