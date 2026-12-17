import { useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { api, saveSession } from '../api';

export default function LoginScreen({ onSignedIn }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(mode) {
    setBusy(true);
    setError('');
    try {
      const name = username.trim();
      const { token } = mode === 'register' ? await api.register(name, password) : await api.login(name, password);
      await saveSession({ token, username: name });
      onSignedIn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={styles.wrap}>
      <Text style={styles.title}>Chat Messenger</Text>
      <TextInput style={styles.input} placeholder="Username" autoCapitalize="none" value={username} onChangeText={setUsername} />
      <TextInput style={styles.input} placeholder="Password" secureTextEntry value={password} onChangeText={setPassword} />
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <Pressable style={styles.button} disabled={busy} onPress={() => submit('login')}>
        <Text style={styles.buttonText}>Log in</Text>
      </Pressable>
      <Pressable disabled={busy} onPress={() => submit('register')}>
        <Text style={styles.link}>New here? Create an account</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flex: 1, justifyContent: 'center', padding: 24, gap: 12 },
  title: { fontSize: 28, fontWeight: '700', textAlign: 'center', marginBottom: 12, color: '#0b5fff' },
  input: { borderWidth: 1, borderColor: '#d0d7e2', borderRadius: 10, padding: 12, fontSize: 16 },
  button: { backgroundColor: '#0b5fff', padding: 14, borderRadius: 10, alignItems: 'center' },
  buttonText: { color: '#fff', fontWeight: '600', fontSize: 16 },
  link: { color: '#0b5fff', textAlign: 'center', marginTop: 8 },
  error: { color: '#c62828' },
});
