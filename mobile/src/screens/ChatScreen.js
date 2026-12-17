import { useEffect, useRef, useState } from 'react';
import { FlatList, KeyboardAvoidingView, Platform, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { api, currentUsername, openConversationSocket } from '../api';

export default function ChatScreen({ chat, onBack }) {
  const [messages, setMessages] = useState([]);
  const [hasMore, setHasMore] = useState(false);
  const [draft, setDraft] = useState('');
  const [typing, setTyping] = useState('');
  const socket = useRef(null);
  const typingTimer = useRef(null);

  useEffect(() => {
    api.messages(chat.id).then((page) => {
      setMessages(page.results);
      setHasMore(page.has_more);
      const last = page.results[page.results.length - 1];
      if (last) api.markRead(chat.id, last.id).catch(() => {});
    });

    socket.current = openConversationSocket(chat.id, (event) => {
      if (event.type === 'message') {
        setMessages((prev) => (prev.some((m) => m.id === event.message.id) ? prev : [...prev, event.message]));
        api.markRead(chat.id, event.message.id).catch(() => {});
        setTyping('');
      } else if (event.type === 'typing') {
        setTyping(`${event.user} is typing…`);
        clearTimeout(typingTimer.current);
        typingTimer.current = setTimeout(() => setTyping(''), 3000);
      }
    });
    return () => {
      socket.current?.close();
      clearTimeout(typingTimer.current);
    };
  }, [chat.id]);

  async function loadOlder() {
    if (!hasMore || messages.length === 0) return;
    const page = await api.messages(chat.id, messages[0].id);
    setMessages((prev) => [...page.results, ...prev]);
    setHasMore(page.has_more);
  }

  async function send() {
    const body = draft.trim();
    if (!body) return;
    setDraft('');
    const message = await api.send(chat.id, body);
    setMessages((prev) => (prev.some((m) => m.id === message.id) ? prev : [...prev, message]));
  }

  function onChangeDraft(text) {
    setDraft(text);
    if (socket.current?.readyState === 1) socket.current.send(JSON.stringify({ type: 'typing' }));
  }

  const reversed = [...messages].reverse();

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={styles.header}>
        <Pressable onPress={onBack}><Text style={styles.link}>‹ Chats</Text></Pressable>
        <Text style={styles.title}>{chat.name}</Text>
        <View style={{ width: 60 }} />
      </View>
      <FlatList
        inverted
        data={reversed}
        keyExtractor={(m) => String(m.id)}
        onEndReached={loadOlder}
        renderItem={({ item }) => {
          const mine = item.sender === currentUsername();
          return (
            <View style={[styles.bubble, mine ? styles.mine : styles.theirs]}>
              {chat.kind === 'group' ? <Text style={styles.sender}>{item.sender}</Text> : null}
              <Text style={mine ? styles.mineText : null}>{item.body}</Text>
            </View>
          );
        }}
      />
      {typing ? <Text style={styles.typing}>{typing}</Text> : null}
      <View style={styles.composer}>
        <TextInput style={styles.input} placeholder="Message" value={draft} onChangeText={onChangeDraft} onSubmitEditing={send} />
        <Pressable style={styles.send} onPress={send}><Text style={styles.sendText}>Send</Text></Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', padding: 16, borderBottomWidth: 1, borderBottomColor: '#eef1f6' },
  title: { fontSize: 18, fontWeight: '700' },
  link: { color: '#0b5fff', width: 60 },
  bubble: { maxWidth: '78%', padding: 10, borderRadius: 14, marginHorizontal: 12, marginVertical: 4 },
  mine: { alignSelf: 'flex-end', backgroundColor: '#0b5fff' },
  theirs: { alignSelf: 'flex-start', backgroundColor: '#eef1f6' },
  mineText: { color: '#fff' },
  sender: { fontSize: 12, fontWeight: '600', color: '#667085', marginBottom: 2 },
  typing: { color: '#667085', paddingHorizontal: 16, fontStyle: 'italic' },
  composer: { flexDirection: 'row', padding: 8, gap: 8, borderTopWidth: 1, borderTopColor: '#eef1f6' },
  input: { flex: 1, borderWidth: 1, borderColor: '#d0d7e2', borderRadius: 20, paddingHorizontal: 14, paddingVertical: 8 },
  send: { justifyContent: 'center', paddingHorizontal: 14, backgroundColor: '#0b5fff', borderRadius: 20 },
  sendText: { color: '#fff', fontWeight: '600' },
});
