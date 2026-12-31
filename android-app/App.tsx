import React, { useEffect, useRef, useState } from 'react';
import { Alert, BackHandler, SafeAreaView } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SpeechArbiter } from './src/audio/speechArbiter';
import { haptics } from './src/haptics/haptics';
import { VisionXClient } from './src/network/visionxClient';
import { GuideScreen } from './src/screens/GuideScreen';
import { HomeScreen } from './src/screens/HomeScreen';
import { TeachEvent, TeachScreen } from './src/screens/TeachScreen';
import {
  deletePrimaryRoute,
  loadPrimaryRoute,
  savePrimaryRoute,
} from './src/storage/routeStore';
import { shared } from './src/theme';
import {
  DirectionMode,
  PRIMARY_ROUTE_ID,
  RouteMemory,
  SensorPacket,
  TurnEvent,
  UserAction,
} from './src/vxn/contracts';
import { VXNRamNetEngine } from './src/vxn/engine';

type Screen = 'HOME' | 'TEACH' | 'GUIDE';
type AppMode = 'IDLE' | 'LEARNING' | 'ASSIST';

const B64_CHARS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
function bytesToBase64(bytes: Uint8Array): string {
  let out = '';
  const len = bytes.length;
  for (let i = 0; i < len; i += 3) {
    const a = bytes[i];
    const b = i + 1 < len ? bytes[i + 1] : 0;
    const c = i + 2 < len ? bytes[i + 2] : 0;
    const triplet = (a << 16) | (b << 8) | c;
    out +=
      B64_CHARS[(triplet >> 18) & 63] +
      B64_CHARS[(triplet >> 12) & 63] +
      (i + 1 < len ? B64_CHARS[(triplet >> 6) & 63] : '=') +
      (i + 2 < len ? B64_CHARS[triplet & 63] : '=');
  }
  return out;
}

const DEFAULT_HOST = '192.168.4.1';
const DEFAULT_PORT = 8766;

export default function App() {
  const engineRef = useRef(new VXNRamNetEngine());
  const speechRef = useRef(new SpeechArbiter());
  const clientRef = useRef<VisionXClient | null>(null);
  const modeRef = useRef<AppMode>('IDLE');
  const screenRef = useRef<Screen>('HOME');

  const [screen, setScreen] = useState<Screen>('HOME');
  const [mode, setMode] = useState<AppMode>('IDLE');
  const [host, setHost] = useState(DEFAULT_HOST);
  const [direction, setDirection] = useState<DirectionMode>('forward');

  const [savedRoute, setSavedRoute] = useState<RouteMemory | null>(null);
  const [modelReady, setModelReady] = useState(false);
  const [connected, setConnected] = useState(false);
  const [connecting, setConnecting] = useState(false);

  const [packets, setPackets] = useState(0);
  const [landmarks, setLandmarks] = useState(0);
  const [teachEvents, setTeachEvents] = useState<TeachEvent[]>([]);
  const [gravity, setGravity] = useState('--');
  const [motionTxt, setMotionTxt] = useState('STOP');
  const [displayTurn, setDisplayTurn] = useState<TurnEvent>('NONE');
  const [completedTurnDeg, setCompletedTurnDeg] = useState(0);
  const [headingDeg, setHeadingDeg] = useState(0);
  const [brightness, setBrightness] = useState<number | null>(null);
  const [previewUri, setPreviewUri] = useState<string | null>(null);
  const [lastAction, setLastAction] = useState<UserAction | null>(null);
  const [statusMsg, setStatusMsg] = useState('Tap Start Teaching to capture landmarks.');

  useEffect(() => {
    modeRef.current = mode;
  }, [mode]);

  useEffect(() => {
    screenRef.current = screen;
  }, [screen]);

  useEffect(() => {
    (async () => {
      try {
        await engineRef.current.init();
        setModelReady(true);
        setSavedRoute(await loadPrimaryRoute());
      } catch (err) {
        setStatusMsg(`Model error: ${String(err)}`);
      }
    })();
    return () => {
      clientRef.current?.disconnect();
      speechRef.current.cancelAll();
      haptics.cancel();
    };
  }, []);

  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (screenRef.current !== 'HOME') {
        haptics.back();
        goHome();
        return true;
      }
      return false;
    });
    return () => sub.remove();
  }, []);

  const stopActiveMode = () => {
    engineRef.current.stop();
    speechRef.current.cancelAll();
    haptics.cancel();
    setMode('IDLE');
  };

  const goHome = () => {
    if (modeRef.current !== 'IDLE') {
      stopActiveMode();
    }
    setScreen('HOME');
  };

  const handlePacket = (pkt: SensorPacket) => {
    setPackets((p) => p + 1);

    if (screenRef.current === 'TEACH' && pkt.jpegBytes && pkt.jpegBytes.length > 0) {
      setPreviewUri(`data:image/jpeg;base64,${bytesToBase64(pkt.jpegBytes)}`);
    }

    if (pkt.imuRows.length > 0 && modeRef.current === 'IDLE') {
      const cal = engineRef.current.calibrator.applyPacket(pkt);
      const last = cal.imuRows[cal.imuRows.length - 1];
      const mag = Math.sqrt(last.ax * last.ax + last.ay * last.ay + last.az * last.az);
      setGravity(`${mag.toFixed(1)}`);
      const ms = engineRef.current.imu.update(cal.imuRows);
      setMotionTxt(ms.motionState === 'WALKING' ? 'WALK' : 'STOP');
      setDisplayTurn(ms.displayTurn);
      setCompletedTurnDeg(ms.completedTurnDeg);
      setHeadingDeg(ms.headingDeg);
    }

    if (modeRef.current === 'LEARNING') {
      try {
        const res = engineRef.current.learn(pkt);
        setLandmarks(res.count);
        setMotionTxt(res.motion.motionState === 'WALKING' ? 'WALK' : 'STOP');
        setDisplayTurn(res.motion.displayTurn);
        setCompletedTurnDeg(res.motion.completedTurnDeg);
        setHeadingDeg(res.motion.headingDeg);
        setBrightness(res.brightness);
        if (pkt.imuRows.length > 0) {
          const last = engineRef.current.calibrator.applyPacket(pkt).imuRows.slice(-1)[0];
          const mag = Math.sqrt(last.ax * last.ax + last.ay * last.ay + last.az * last.az);
          setGravity(`${mag.toFixed(1)}`);
        }

        if (res.added || res.updatedTurn) {
          if (res.turnTag !== 'NONE') haptics.turnRecorded(res.turnTag);
          else haptics.landmarkSaved();
          setTeachEvents((prev) =>
            [
              {
                id: `${Date.now()}-${res.count}-${Math.random()}`,
                label: `#${res.count} · ${res.reason}`,
                turnTag: res.turnTag,
              },
              ...prev,
            ].slice(0, 4)
          );
          setStatusMsg(`Saved #${res.count} · ${res.reason}`);
        } else if (res.count === 0) {
          setStatusMsg(
            res.reason.startsWith('too_dark')
              ? `Too dark (${res.reason})`
              : `Waiting: ${res.reason}`
          );
        }
      } catch (err) {
        setStatusMsg(`Learn error: ${String(err)}`);
      }
    } else if (modeRef.current === 'ASSIST') {
      try {
        const { action, motion } = engineRef.current.assist(pkt);
        setLastAction(action);
        setMotionTxt(motion.motionState === 'WALKING' ? 'WALK' : 'STOP');
        setDisplayTurn(motion.displayTurn);
        setCompletedTurnDeg(motion.completedTurnDeg);
        setHeadingDeg(motion.headingDeg);
        speechRef.current.speakAction(action);
        haptics.forAction(action.action);
      } catch {
        // ignore transient frame error during active assist
      }
    }
  };

  const onConnectToggle = () => {
    if (connected || connecting) {
      clientRef.current?.disconnect();
      setConnected(false);
      setConnecting(false);
      stopActiveMode();
      haptics.disconnected();
      speechRef.current.speak('Disconnected', 'FAULT');
      return;
    }
    setPackets(0);
    setConnecting(true);
    const client = new VisionXClient(host.trim(), DEFAULT_PORT, {
      onConnected: () => {
        setConnecting(false);
        setConnected(true);
        haptics.connected();
        speechRef.current.speak('Connected', 'ROUTE');
      },
      onPacket: handlePacket,
      onFault: () => {
        haptics.warning();
      },
      onDisconnected: () => {
        setConnecting(false);
        setConnected(false);
        stopActiveMode();
        haptics.disconnected();
      },
    });
    clientRef.current = client;
    client.connect();
  };

  const onOpenTeach = () => {
    setTeachEvents([]);
    setLandmarks(0);
    setStatusMsg(connected ? 'Ready. Tap Start Teaching.' : 'Connect belt on Home first.');
    setScreen('TEACH');
  };

  const onOpenGuide = async () => {
    const route = savedRoute ?? (await loadPrimaryRoute());
    if (!route || route.nodes.length === 0) {
      haptics.warning();
      speechRef.current.speak('Teach a route first.', 'ROUTE');
      Alert.alert(
        'Teach Route First',
        'No route is saved yet. Teach a route first to start guiding.',
        [
          { text: 'Cancel', style: 'cancel', onPress: () => haptics.tap() },
          { text: 'Teach Route', onPress: () => { haptics.confirm(); onOpenTeach(); } },
        ]
      );
      return;
    }
    setSavedRoute(route);
    setLastAction(null);
    haptics.confirm();
    setScreen('GUIDE');
  };

  const onStartTeaching = () => {
    if (!connected || !modelReady) {
      haptics.warning();
      speechRef.current.speak('Connect belt first', 'ROUTE');
      setStatusMsg('Connect belt on Home first.');
      return;
    }
    engineRef.current.startLearning(PRIMARY_ROUTE_ID, direction, savedRoute);
    setLandmarks(0);
    setTeachEvents([]);
    setMode('LEARNING');
    haptics.confirm();
    setStatusMsg(`Teaching ${direction} pass...`);
    speechRef.current.speak(`Teaching ${direction} route`, 'ROUTE');
  };

  const onFinishSave = async () => {
    try {
      const mem = engineRef.current.finishLearning();
      await savePrimaryRoute(mem);
      setSavedRoute(mem);
      setMode('IDLE');
      haptics.routeSaved();
      setStatusMsg(`Saved ${mem.nodes.length} nodes.`);
      speechRef.current.speak('Route saved', 'ROUTE');
    } catch (err) {
      haptics.warning();
      setMode('IDLE');
      setStatusMsg(String(err));
      speechRef.current.speak('Need more landmarks', 'ROUTE');
    }
  };

  const onCancelTeaching = () => {
    stopActiveMode();
    haptics.emergencyStop();
    setStatusMsg('Cancelled.');
  };

  const onStartGuiding = () => {
    if (!connected || !modelReady) {
      haptics.warning();
      speechRef.current.speak('Connect belt first', 'ROUTE');
      return;
    }
    if (!savedRoute || savedRoute.nodes.length === 0) {
      haptics.warning();
      return;
    }
    try {
      engineRef.current.startAssist(savedRoute, direction);
      setLastAction(null);
      setMode('ASSIST');
      haptics.confirm();
      speechRef.current.speak(
        direction === 'reverse' ? 'Return guidance started' : 'Guidance started',
        'ROUTE'
      );
    } catch {
      haptics.warning();
    }
  };

  const onStopGuiding = () => {
    stopActiveMode();
    haptics.emergencyStop();
  };

  const onDeleteRoute = async () => {
    stopActiveMode();
    await deletePrimaryRoute();
    setSavedRoute(null);
    setTeachEvents([]);
    setLandmarks(0);
    setLastAction(null);
    haptics.routeDeleted();
    speechRef.current.speak('Route deleted', 'ROUTE');
  };

  return (
    <SafeAreaView style={shared.safe}>
      <StatusBar style="light" />
      {screen === 'HOME' && (
        <HomeScreen
          host={host}
          onChangeHost={setHost}
          connected={connected}
          connecting={connecting}
          packets={packets}
          gravity={gravity}
          headingDeg={headingDeg}
          savedRoute={savedRoute}
          onConnectToggle={onConnectToggle}
          onOpenTeach={onOpenTeach}
          onOpenGuide={onOpenGuide}
          onDeleteRoute={onDeleteRoute}
        />
      )}
      {screen === 'TEACH' && (
        <TeachScreen
          connected={connected}
          isTeaching={mode === 'LEARNING'}
          direction={direction}
          onChangeDirection={setDirection}
          gravity={gravity}
          motionTxt={motionTxt}
          headingDeg={headingDeg}
          displayTurn={displayTurn}
          completedTurnDeg={completedTurnDeg}
          brightness={brightness}
          previewUri={previewUri}
          landmarks={landmarks}
          events={teachEvents}
          statusMsg={statusMsg}
          onBack={goHome}
          onStartTeaching={onStartTeaching}
          onFinishSave={onFinishSave}
          onCancelTeaching={onCancelTeaching}
        />
      )}
      {screen === 'GUIDE' && (
        <GuideScreen
          connected={connected}
          isGuiding={mode === 'ASSIST'}
          direction={direction}
          onChangeDirection={setDirection}
          savedRoute={savedRoute}
          lastAction={lastAction}
          displayTurn={displayTurn}
          completedTurnDeg={completedTurnDeg}
          onBack={goHome}
          onStartGuiding={onStartGuiding}
          onStopGuiding={onStopGuiding}
        />
      )}
    </SafeAreaView>
  );
}
