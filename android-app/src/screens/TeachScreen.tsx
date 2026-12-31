import React from 'react';
import {
  Image,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { haptics } from '../haptics/haptics';
import { C, shared } from '../theme';
import { DirectionMode, TurnEvent, formatTurnLabel } from '../vxn/contracts';

export interface TeachEvent {
  id: string;
  label: string;
  turnTag: TurnEvent;
}

interface TeachScreenProps {
  connected: boolean;
  isTeaching: boolean;
  direction: DirectionMode;
  onChangeDirection: (d: DirectionMode) => void;
  gravity: string;
  motionTxt: string;
  headingDeg: number;
  displayTurn: TurnEvent;
  completedTurnDeg: number;
  brightness: number | null;
  previewUri: string | null;
  landmarks: number;
  events: TeachEvent[];
  statusMsg: string;
  onBack: () => void;
  onStartTeaching: () => void;
  onFinishSave: () => void;
  onCancelTeaching: () => void;
}

export function TeachScreen({
  connected,
  isTeaching,
  direction,
  onChangeDirection,
  gravity,
  motionTxt,
  headingDeg,
  displayTurn,
  completedTurnDeg,
  brightness,
  previewUri,
  landmarks,
  events,
  statusMsg,
  onBack,
  onStartTeaching,
  onFinishSave,
  onCancelTeaching,
}: TeachScreenProps) {
  const topTag = isTeaching ? 'REC' : connected ? 'CONNECTED' : 'OFFLINE';
  const turnLabel = formatTurnLabel(displayTurn, completedTurnDeg);
  const visibleEvents = events.slice(0, 2);

  return (
    <View style={shared.page}>
      {/* Compact Header */}
      <View style={shared.topBar}>
        <TouchableOpacity
          style={shared.backBtn}
          onPress={() => {
            haptics.back();
            onBack();
          }}
          accessibilityRole="button"
        >
          <Text style={shared.backText}>‹ Home</Text>
        </TouchableOpacity>
        <Text style={shared.screenTitle}>Teach Route</Text>
        <View style={[shared.tag, (isTeaching || connected) && shared.tagActive]}>
          <Text style={[shared.tagText, (isTeaching || connected) && shared.tagTextActive]}>
            {topTag}
          </Text>
        </View>
      </View>

      {/* Compact Direction Toggle */}
      <View style={shared.row}>
        <TouchableOpacity
          style={[shared.dirBtn, direction === 'forward' && shared.dirBtnActive]}
          onPress={() => {
            if (!isTeaching) {
              haptics.toggle();
              onChangeDirection('forward');
            }
          }}
          disabled={isTeaching}
          accessibilityRole="button"
        >
          <Text style={[shared.dirText, direction === 'forward' && shared.dirTextActive]}>
            Forward
          </Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[shared.dirBtn, direction === 'reverse' && shared.dirBtnActive]}
          onPress={() => {
            if (!isTeaching) {
              haptics.toggle();
              onChangeDirection('reverse');
            }
          }}
          disabled={isTeaching}
          accessibilityRole="button"
        >
          <Text style={[shared.dirText, direction === 'reverse' && shared.dirTextActive]}>
            Reverse (180°)
          </Text>
        </TouchableOpacity>
      </View>

      {/* Main Zero-Scroll Hero Card */}
      <View style={s.heroCard}>
        <View style={s.topRow}>
          <View style={s.previewWrap}>
            {previewUri ? (
              <Image
                source={{ uri: previewUri }}
                style={s.previewImg}
                resizeMode="cover"
                accessibilityLabel="Live belt camera preview"
              />
            ) : (
              <View style={s.previewEmpty}>
                <Text style={shared.muted}>NO CAM</Text>
              </View>
            )}
            <Text style={s.camMeta}>
              {brightness !== null ? `Light ${brightness}/255` : 'Cam Live'}
            </Text>
          </View>

          <View style={s.countCol}>
            <Text style={s.eyebrow}>LANDMARKS</Text>
            <Text style={s.count}>{landmarks}</Text>
            <View style={[s.turnPill, displayTurn !== 'NONE' && s.turnPillActive]}>
              <Text style={[s.turnPillText, displayTurn !== 'NONE' && s.turnPillTextActive]}>
                {turnLabel}
              </Text>
            </View>
          </View>
        </View>

        <View style={shared.statsRow}>
          <View style={shared.statCell}>
            <Text style={shared.statLabel}>HDG</Text>
            <Text style={shared.statValue}>{headingDeg.toFixed(0)}°</Text>
          </View>
          <View style={shared.statCell}>
            <Text style={shared.statLabel}>|a|</Text>
            <Text style={shared.statValue}>{gravity}</Text>
          </View>
          <View style={shared.statCell}>
            <Text style={shared.statLabel}>MOTION</Text>
            <Text style={shared.statValue}>{motionTxt}</Text>
          </View>
        </View>

        <View style={s.statusLine}>
          <Text style={s.statusText} numberOfLines={2}>
            {statusMsg}
          </Text>
        </View>

        {/* Last 2 saved memory nodes (fixed compact slot) */}
        <View style={s.nodesBox}>
          {visibleEvents.length === 0 ? (
            <Text style={s.emptyNodes}>
              {isTeaching ? 'Waiting for landmark...' : 'No nodes captured yet'}
            </Text>
          ) : (
            visibleEvents.map((ev) => (
              <View key={ev.id} style={s.eventRow}>
                <Text style={s.eventText} numberOfLines={1}>
                  {ev.label}
                </Text>
                <Text style={s.eventTag}>
                  {ev.turnTag === 'TURNAROUND' ? '180°' : ev.turnTag === 'NONE' ? 'NODE' : ev.turnTag}
                </Text>
              </View>
            ))
          )}
        </View>
      </View>

      {/* Bottom Pinned Controls */}
      {isTeaching ? (
        <View style={{ gap: 10 }}>
          <TouchableOpacity
            style={shared.btnSolidLight}
            onPress={onFinishSave}
            accessibilityRole="button"
          >
            <Text style={shared.btnTextDark}>Finish &amp; Save ({landmarks})</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={shared.btnOutline}
            onPress={onCancelTeaching}
            accessibilityRole="button"
          >
            <Text style={shared.btnText}>Cancel</Text>
          </TouchableOpacity>
        </View>
      ) : (
        <TouchableOpacity
          style={shared.btnSolidLight}
          onPress={onStartTeaching}
          accessibilityRole="button"
        >
          <Text style={shared.btnTextDark}>Start Teaching</Text>
        </TouchableOpacity>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  heroCard: {
    flex: 1,
    backgroundColor: C.surface,
    borderColor: C.borderStrong,
    borderWidth: 1.5,
    borderRadius: 18,
    padding: 14,
    justifyContent: 'space-between',
    gap: 10,
  },
  topRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
  },
  previewWrap: {
    alignItems: 'center',
    gap: 4,
  },
  previewImg: {
    width: 132,
    height: 99,
    borderRadius: 11,
    borderWidth: 1,
    borderColor: C.borderStrong,
    backgroundColor: C.bg,
  },
  previewEmpty: {
    width: 132,
    height: 99,
    borderRadius: 11,
    borderWidth: 1,
    borderColor: C.border,
    backgroundColor: C.bg,
    alignItems: 'center',
    justifyContent: 'center',
  },
  camMeta: {
    color: C.textMuted,
    fontSize: 10,
    fontWeight: '700',
  },
  countCol: {
    flex: 1,
    alignItems: 'center',
    gap: 4,
  },
  eyebrow: {
    color: C.textMuted,
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 1.3,
  },
  count: {
    color: C.text,
    fontSize: 54,
    fontWeight: '800',
    lineHeight: 58,
  },
  turnPill: {
    borderWidth: 1,
    borderColor: C.borderStrong,
    backgroundColor: C.bg,
    borderRadius: 999,
    paddingHorizontal: 14,
    paddingVertical: 5,
  },
  turnPillActive: {
    borderColor: C.borderAccent,
    backgroundColor: C.whiteBtnBg,
  },
  turnPillText: {
    color: C.textSecondary,
    fontSize: 12,
    fontWeight: '800',
    letterSpacing: 0.6,
  },
  turnPillTextActive: {
    color: C.whiteBtnText,
  },
  statusLine: {
    backgroundColor: C.bg,
    borderColor: C.border,
    borderWidth: 1,
    borderRadius: 11,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  statusText: {
    color: C.text,
    fontSize: 13,
    fontWeight: '600',
    textAlign: 'center',
  },
  nodesBox: {
    gap: 7,
    minHeight: 82,
    justifyContent: 'center',
  },
  emptyNodes: {
    color: C.textMuted,
    fontSize: 12,
    textAlign: 'center',
  },
  eventRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    backgroundColor: C.bg,
    borderColor: C.border,
    borderWidth: 1,
    borderRadius: 10,
    paddingVertical: 9,
    paddingHorizontal: 12,
  },
  eventText: { color: C.text, fontSize: 13, fontWeight: '600', flex: 1 },
  eventTag: { color: C.textSecondary, fontSize: 11, fontWeight: '800', marginLeft: 8 },
});
