import React from 'react';
import {
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { haptics } from '../haptics/haptics';
import { C, shared } from '../theme';
import { ActionKind, DirectionMode, RouteMemory, TurnEvent, UserAction, formatTurnLabel } from '../vxn/contracts';

interface GuideScreenProps {
  connected: boolean;
  isGuiding: boolean;
  direction: DirectionMode;
  onChangeDirection: (d: DirectionMode) => void;
  savedRoute: RouteMemory | null;
  lastAction: UserAction | null;
  displayTurn: TurnEvent;
  completedTurnDeg: number;
  onBack: () => void;
  onStartGuiding: () => void;
  onStopGuiding: () => void;
}

function actionGlyph(action?: ActionKind): string {
  switch (action) {
    case 'CONTINUE_STRAIGHT':
      return '↑';
    case 'PREPARE_LEFT':
      return '↖';
    case 'PREPARE_RIGHT':
      return '↗';
    case 'TURN_LEFT':
      return '←';
    case 'TURN_RIGHT':
      return '→';
    case 'TURN_AROUND':
      return '↺';
    case 'ARRIVED':
      return '◎';
    case 'STOP_OFF_ROUTE':
    case 'STOP_OBSTACLE':
    case 'STOP_SENSOR_FAULT':
      return '■';
    case 'SLOW_DOWN_UNCERTAIN':
    default:
      return '•';
  }
}

export function GuideScreen({
  connected,
  isGuiding,
  direction,
  onChangeDirection,
  savedRoute,
  lastAction,
  displayTurn,
  completedTurnDeg,
  onBack,
  onStartGuiding,
  onStopGuiding,
}: GuideScreenProps) {
  const hasExplicitReverse =
    savedRoute ? savedRoute.nodes.some((n) => n.direction === 'reverse') : false;
  const pct = lastAction ? Math.max(0, Math.min(100, lastAction.progressPercent)) : 0;
  const topTag = isGuiding ? 'GUIDING' : connected ? 'CONNECTED' : 'OFFLINE';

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
        <Text style={shared.screenTitle}>Guide</Text>
        <View style={[shared.tag, (isGuiding || connected) && shared.tagActive]}>
          <Text style={[shared.tagText, (isGuiding || connected) && shared.tagTextActive]}>
            {topTag}
          </Text>
        </View>
      </View>

      {/* Compact Direction Toggle */}
      <View style={shared.row}>
        <TouchableOpacity
          style={[shared.dirBtn, direction === 'forward' && shared.dirBtnActive]}
          onPress={() => {
            if (!isGuiding) {
              haptics.toggle();
              onChangeDirection('forward');
            }
          }}
          disabled={isGuiding}
          accessibilityRole="button"
        >
          <Text style={[shared.dirText, direction === 'forward' && shared.dirTextActive]}>
            Forward
          </Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[shared.dirBtn, direction === 'reverse' && shared.dirBtnActive]}
          onPress={() => {
            if (!isGuiding) {
              haptics.toggle();
              onChangeDirection('reverse');
            }
          }}
          disabled={isGuiding}
          accessibilityRole="button"
        >
          <Text style={[shared.dirText, direction === 'reverse' && shared.dirTextActive]}>
            {hasExplicitReverse ? 'Reverse (180°)' : 'Return (180°)'}
          </Text>
        </TouchableOpacity>
      </View>

      {/* Giant Instruction Hero */}
      <View style={s.heroCard}>
        <Text style={s.glyph}>{actionGlyph(lastAction?.action)}</Text>
        <Text style={s.spoken}>
          {isGuiding ? (lastAction?.spoken ?? 'Aligning route...') : 'Ready to guide'}
        </Text>
        <Text style={s.sub}>
          {lastAction
            ? `${lastAction.status} · ${lastAction.confidenceLabel}`
            : 'Keep belt centered and walk steadily'}
        </Text>

        <View style={s.progressWrap}>
          <View style={s.progressTrack}>
            <View style={[s.progressFill, { width: `${pct}%` }]} />
          </View>
          <View style={s.progressMeta}>
            <Text style={shared.muted}>
              {lastAction && lastAction.totalNodes > 0
                ? `Node ${(lastAction.matchedNodeId ?? 0) + 1} / ${lastAction.totalNodes}`
                : 'Node --'}
            </Text>
            <Text style={shared.muted}>{pct}%</Text>
          </View>
        </View>
      </View>

      {/* Compact 4-Tile DTW & IMU Strip */}
      <View style={shared.statsRow}>
        <View style={shared.statCell}>
          <Text style={shared.statLabel}>SIM</Text>
          <Text style={shared.statValue}>
            {lastAction?.similarity !== null && lastAction?.similarity !== undefined
              ? lastAction.similarity.toFixed(2)
              : '--'}
          </Text>
        </View>
        <View style={shared.statCell}>
          <Text style={shared.statLabel}>DTW</Text>
          <Text style={shared.statValue}>
            {lastAction?.dtwCost !== null && lastAction?.dtwCost !== undefined
              ? lastAction.dtwCost.toFixed(2)
              : '--'}
          </Text>
        </View>
        <View style={shared.statCell}>
          <Text style={shared.statLabel}>ERR</Text>
          <Text style={shared.statValue}>
            {lastAction?.headingErrorDeg !== null && lastAction?.headingErrorDeg !== undefined
              ? `${lastAction.headingErrorDeg.toFixed(0)}°`
              : '--'}
          </Text>
        </View>
        <View style={shared.statCell}>
          <Text style={shared.statLabel}>TURN</Text>
          <Text style={shared.statValue} numberOfLines={1}>
            {formatTurnLabel(displayTurn, completedTurnDeg).replace('STRAIGHT', 'STR')}
          </Text>
        </View>
      </View>

      {/* Pinned Bottom Button */}
      {isGuiding ? (
        <TouchableOpacity
          style={shared.stopBtn}
          onPress={onStopGuiding}
          accessibilityRole="button"
        >
          <Text style={shared.stopText}>STOP</Text>
        </TouchableOpacity>
      ) : (
        <TouchableOpacity
          style={shared.btnSolidLight}
          onPress={onStartGuiding}
          accessibilityRole="button"
        >
          <Text style={shared.btnTextDark}>Begin Guidance</Text>
        </TouchableOpacity>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  heroCard: {
    flex: 1,
    backgroundColor: C.surface,
    borderColor: C.borderAccent,
    borderWidth: 1.5,
    borderRadius: 20,
    padding: 20,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  glyph: {
    color: C.text,
    fontSize: 80,
    fontWeight: '700',
    lineHeight: 88,
  },
  spoken: {
    color: C.text,
    fontSize: 25,
    fontWeight: '800',
    textAlign: 'center',
  },
  sub: {
    color: C.textSecondary,
    fontSize: 13,
    fontWeight: '600',
  },
  progressWrap: {
    width: '100%',
    marginTop: 18,
    gap: 6,
  },
  progressTrack: {
    width: '100%',
    height: 10,
    backgroundColor: C.bg,
    borderColor: C.border,
    borderWidth: 1,
    borderRadius: 999,
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    backgroundColor: C.text,
    borderRadius: 999,
  },
  progressMeta: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
});
