import AsyncStorage from '@react-native-async-storage/async-storage';
import Constants from 'expo-constants';

export const API_URL = Constants.expoConfig?.extra?.apiUrl ?? 'http://localhost:8000';
const SESSION_KEY = 'chat-session';

let token = null;
let username = null;

export const currentUsername = () => username;

export async function loadSession() {
  const saved = JSON.parse((await AsyncStorage.getItem(SESSION_KEY)) || 'null');
  token = saved?.token ?? null;
  username = saved?.username ?? null;
  return Boolean(token);
}

export async function saveSession(session) {
  token = session?.token ?? null;
  username = session?.username ?? null;
  if (session) await AsyncStorage.setItem(SESSION_KEY, JSON.stringify(session));
  else await AsyncStorage.removeItem(SESSION_KEY);
}

async function request(path, { method = 'GET', body } = {}) {
  const res = await fetch(`${API_URL}/api${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Token ${token}` } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const message = data.detail || Object.values(data).flat().join(' ') || `Request failed (${res.status})`;
    throw new Error(message);
  }
  return data;
}

export const api = {
  login: (username, password) => request('/auth/token/', { method: 'POST', body: { username, password } }),
  register: (username, password) => request('/auth/register/', { method: 'POST', body: { username, password } }),
  conversations: () => request('/conversations/'),
  startDirect: (username) => request('/conversations/direct/', { method: 'POST', body: { username } }),
  messages: (id, before) => request(`/conversations/${id}/messages/${before ? `?before=${before}` : ''}`),
  send: (id, body) => request(`/conversations/${id}/messages/`, { method: 'POST', body: { body } }),
  markRead: (id, messageId) => request(`/conversations/${id}/read/`, { method: 'POST', body: { message_id: messageId } }),
};

export function openConversationSocket(id, onEvent) {
  const wsUrl = API_URL.replace(/^http/, 'ws');
  const socket = new WebSocket(`${wsUrl}/ws/conversations/${id}/?token=${token}`);
  socket.onmessage = (e) => onEvent(JSON.parse(e.data));
  return socket;
}
