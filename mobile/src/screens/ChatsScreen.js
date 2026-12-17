import { useCallback, useEffect, useState } from 'react';
import { FlatList, Pressable, RefreshControl, StyleSheet, Text, TextInput, View } from 'react-native';

import { api } from '../api';

export default function ChatsScreen({ onOpen, onSignOut }) {
  const [chats, setChats] = useState([]);
  const [loading, setLoading] = useState(false);
  const [newUser, setNewUser] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setChats(await api.conversations());
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  async function startChat() {
    setError('');
    try {
      const chat = await api.startDirect(newUser.trim());
      setNewUser('');
      onOpen(chat);
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <View style={{ flex: 1 }}>
      <View style={styles.header}>
        <Text style={styles.title}>Chats</Text>
        <Pressable onPress={onSignOut}><Text style={styles.link}>Sign out</Text></Pressable>
      </View>
      <View style={styles.newRow}>
        <TextInput style={styles.input} placeholder="Start a chat with (username)" autoCapitalize="none"
          value={newUser} onChangeText={setNewUser} onSubmitEditing={startChat} />
      </View>
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <FlatList
        data={chats}
        keyExtractor={(c) => String(c.id)}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={load} />}
        renderItem={({ item }) => (
          <Pressable style={styles.row} onPress={() => onOpen(item)}>
            <View style={{ flex: 1 }}>
              <Text style={styles.name}>{item.name}</Text>
              <Text style={styles.preview} numberOfLines={1}>{item.last_message?.body ?? 'No messages yet'}</Text>
            </View>
            {item.unread > 0 ? <Text style={styles.badge}>{item.unread}</Text> : null}
          </Pressable>
        )}
        ListEmptyComponent={!loading ? <Text style={styles.empty}>No chats yet. Start one above.</Text> : null}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', padding: 16 },
  title: { fontSize: 24, fontWeight: '700' },
  link: { color: '#0b5fff' },
  newRow: { paddingHorizontal: 16, paddingBottom: 8 },
  input: { borderWidth: 1, borderColor: '#d0d7e2', borderRadius: 10, padding: 10 },
  row: { flexDirection: 'row', alignItems: 'center', padding: 16, borderBottomWidth: 1, borderBottomColor: '#eef1f6' },
  name: { fontSize: 16, fontWeight: '600' },
  preview: { color: '#667085', marginTop: 2 },
  badge: { backgroundColor: '#0b5fff', color: '#fff', borderRadius: 12, minWidth: 24, textAlign: 'center', paddingHorizontal: 6, overflow: 'hidden' },
  error: { color: '#c62828', paddingHorizontal: 16 },
  empty: { textAlign: 'center', color: '#667085', marginTop: 32 },
});
