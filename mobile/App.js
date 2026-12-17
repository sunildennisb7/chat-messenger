import { useEffect, useState } from 'react';
import { ActivityIndicator, SafeAreaView, StyleSheet } from 'react-native';
import { StatusBar } from 'expo-status-bar';

import { loadSession, saveSession } from './src/api';
import LoginScreen from './src/screens/LoginScreen';
import ChatsScreen from './src/screens/ChatsScreen';
import ChatScreen from './src/screens/ChatScreen';

export default function App() {
  const [ready, setReady] = useState(false);
  const [signedIn, setSignedIn] = useState(false);
  const [openChat, setOpenChat] = useState(null);

  useEffect(() => {
    loadSession().then((ok) => {
      setSignedIn(ok);
      setReady(true);
    });
  }, []);

  async function signOut() {
    await saveSession(null);
    setOpenChat(null);
    setSignedIn(false);
  }

  let screen;
  if (!ready) screen = <ActivityIndicator style={{ flex: 1 }} />;
  else if (!signedIn) screen = <LoginScreen onSignedIn={() => setSignedIn(true)} />;
  else if (openChat) screen = <ChatScreen chat={openChat} onBack={() => setOpenChat(null)} />;
  else screen = <ChatsScreen onOpen={setOpenChat} onSignOut={signOut} />;

  return (
    <SafeAreaView style={styles.root}>
      <StatusBar style="dark" />
      {screen}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({ root: { flex: 1, backgroundColor: '#fff' } });
