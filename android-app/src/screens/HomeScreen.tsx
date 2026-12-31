import React from 'react';
import {
  Alert,
  Image,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { haptics } from '../haptics/haptics';
import { C, shared } from '../theme';
import { RouteMemory } from '../vxn/contracts';

interface HomeScreenProps {
  host: string;
  onChangeHost: (v: string) => void;
  connected: boolean;
  connecting: boolean;
  packets: number;
  gravity: string;
  headingDeg: number;
  savedRoute: RouteMemory | null;
  onConnectToggle: () => void;
  onOpenTeach: () => void;
  onOpenGuide: () => void;
  onDeleteRoute: () => void;
}

export function HomeScreen({
  host,
  onChangeHost,
  connected,
  connecting,
  packets,
  gravity,
  headingDeg,
  savedRoute,
  onConnectToggle,
  onOpenTeach,
  onOpenGuide,
  onDeleteRoute,
}: HomeScreenProps) {
  const totalNodes = savedRoute ? savedRoute.nodes.length : 0;
  const junctionCount = savedRoute?.junctions?.length ?? 0;

  const statusTag = connected ? 'CONNECTED' : connecting ? 'WAIT...' : 'OFFLINE';

  const confirmDelete = () => {
    haptics.warning();
    Alert.alert(
      'Delete Saved Route?',
      'Remove the stored route memory permanently?',
      [
        { text: 'Cancel', style: 'cancel', onPress: () => haptics.tap() },
        { text: 'Delete', style: 'destructive', onPress: onDeleteRoute },
      ]
    );
  };

  return (
    <View style={shared.page}>
      {/* Compact Header: VX Logo + Name + ONE small status tag */}
      <View style={shared.topBar}>
        <View style={s.brandLeft}>
          <Image
            source={require('../../assets/visionx_logo.png')}
            style={s.logo}
            accessibilityLabel="VisionX VX logo"
          />
          <View>
            <Text style={s.title}>VisionX</Text>
            <Text style={s.subtitle}>Belt Controller</Text>
          </View>
        </View>
        <View style={[shared.tag, connected && shared.tagActive]}>
          <Text style={[shared.tagText, connected && shared.tagTextActive]}>
            {statusTag}
          </Text>
        </View>
      </View>

      {/* Compact Connection Row */}
      <View style={shared.card}>
        <View style={s.connectRow}>
          <TextInput
            style={[shared.input, { flex: 1 }]}
            value={host}
            onChangeText={onChangeHost}
            placeholder="192.168.4.1"
            placeholderTextColor={C.textMuted}
            editable={!connected && !connecting}
            accessibilityLabel="Pi hotspot IP address"
          />
          <TouchableOpacity
            style={[
              s.connectBtn,
              connected ? shared.btnOutline : shared.btnSolidLight,
            ]}
            onPress={() => {
              haptics.tap();
              onConnectToggle();
            }}
            accessibilityRole="button"
          >
            <Text style={connected ? shared.btnText : shared.btnTextDark}>
              {connected ? 'Disconnect' : 'Connect'}
            </Text>
          </TouchableOpacity>
        </View>

        <View style={shared.statsRow}>
          <View style={shared.statCell}>
            <Text style={shared.statLabel}>PKT</Text>
            <Text style={shared.statValue}>{packets}</Text>
          </View>
          <View style={shared.statCell}>
            <Text style={shared.statLabel}>|a|</Text>
            <Text style={shared.statValue}>{gravity}</Text>
          </View>
          <View style={shared.statCell}>
            <Text style={shared.statLabel}>HDG</Text>
            <Text style={shared.statValue}>{headingDeg.toFixed(0)}°</Text>
          </View>
        </View>
      </View>

      {/* Single Route Memory Row */}
      <View style={[shared.card, s.routeBar]}>
        <View style={{ flex: 1 }}>
          <Text style={s.routeTitle}>
            {savedRoute ? `Route Saved · ${totalNodes} nodes` : 'No Route Saved'}
          </Text>
          {savedRoute && junctionCount > 0 ? (
            <Text style={shared.muted}>{junctionCount} junction{junctionCount > 1 ? 's' : ''} mapped</Text>
          ) : (
            <Text style={shared.muted}>
              {savedRoute ? 'Stored until deleted' : 'Teach a route to enable guiding'}
            </Text>
          )}
        </View>
        {savedRoute && (
          <TouchableOpacity
            style={s.delBtn}
            onPress={confirmDelete}
            accessibilityRole="button"
            accessibilityLabel="Delete saved route"
          >
            <Text style={s.delText}>Delete</Text>
          </TouchableOpacity>
        )}
      </View>

      {/* Two Big Zero-Scroll Entry Buttons */}
      <View style={s.actionsWrap}>
        <TouchableOpacity
          style={s.bigCardBtn}
          onPress={() => {
            haptics.confirm();
            onOpenTeach();
          }}
          accessibilityRole="button"
          accessibilityLabel="Open Teach Route"
        >
          <Text style={s.bigGlyph}>＋</Text>
          <Text style={s.bigTitle}>Teach Route</Text>
          <Text style={s.bigSub}>Save landmarks &amp; turns</Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[s.bigCardBtn, savedRoute ? s.bigCardBtnPrimary : null]}
          onPress={onOpenGuide}
          accessibilityRole="button"
          accessibilityLabel="Open Start Guiding"
        >
          <Text style={[s.bigGlyph, savedRoute ? s.darkText : null]}>↑</Text>
          <Text style={[s.bigTitle, savedRoute ? s.darkText : null]}>Start Guiding</Text>
          <Text style={[s.bigSub, savedRoute ? s.darkSub : null]}>
            {savedRoute ? 'Voice & graded haptics' : 'Teach route first'}
          </Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  brandLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 11,
  },
  logo: {
    width: 46,
    height: 46,
    borderRadius: 11,
  },
  title: {
    color: C.text,
    fontSize: 17,
    fontWeight: '800',
    lineHeight: 20,
  },
  subtitle: {
    color: C.textMuted,
    fontSize: 10,
    fontWeight: '600',
    letterSpacing: 0.3,
  },
  connectRow: {
    flexDirection: 'row',
    gap: 8,
    alignItems: 'center',
  },
  connectBtn: {
    width: 124,
    paddingVertical: 12,
    borderRadius: 12,
  },
  routeBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 13,
  },
  routeTitle: {
    color: C.text,
    fontSize: 15,
    fontWeight: '700',
  },
  delBtn: {
    borderWidth: 1,
    borderColor: C.borderStrong,
    backgroundColor: C.bg,
    borderRadius: 10,
    paddingHorizontal: 14,
    paddingVertical: 9,
  },
  delText: {
    color: C.textSecondary,
    fontSize: 13,
    fontWeight: '700',
  },
  actionsWrap: {
    flex: 1,
    gap: 12,
  },
  bigCardBtn: {
    flex: 1,
    backgroundColor: C.surface,
    borderColor: C.borderStrong,
    borderWidth: 1.5,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 4,
    padding: 16,
  },
  bigCardBtnPrimary: {
    backgroundColor: C.whiteBtnBg,
    borderColor: C.whiteBtnBg,
  },
  bigGlyph: {
    color: C.text,
    fontSize: 36,
    fontWeight: '700',
    lineHeight: 40,
  },
  bigTitle: {
    color: C.text,
    fontSize: 22,
    fontWeight: '800',
  },
  bigSub: {
    color: C.textMuted,
    fontSize: 13,
    fontWeight: '600',
  },
  darkText: {
    color: C.whiteBtnText,
  },
  darkSub: {
    color: '#3A404B',
  },
});
