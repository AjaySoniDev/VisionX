import { NativeModules, Vibration } from 'react-native';
import { ActionKind, TurnEvent } from '../vxn/contracts';

const NativeHaptics: {
  playWaveform?: (timings: number[], amplitudes: number[]) => void;
  playOneShot?: (durationMs: number, amplitude: number) => void;
  cancel?: () => void;
} | undefined = NativeModules.VisionXHaptics;

/**
 * Full amplitude-graded tactile language for earphone-free navigation.
 * Intensity scale (0..255 on Android VibrationEffect):
 *   - Micro / Light:  55–95   (button taps, straight heartbeat, landmarks)
 *   - Medium:         120–165 (prepare turns, toggles, mode navigation)
 *   - Firm:           195–230 (LEFT/RIGHT turn commands, confirmations)
 *   - Hard / Max:     245–255 (180° reverse, off-route, obstacle/fault alarms)
 */
function pulse(durationMs: number, amplitude: number): void {
  if (NativeHaptics?.playOneShot) {
    NativeHaptics.playOneShot(durationMs, amplitude);
  } else {
    Vibration.vibrate(durationMs);
  }
}

function wave(timings: number[], amplitudes: number[]): void {
  if (NativeHaptics?.playWaveform) {
    NativeHaptics.playWaveform(timings, amplitudes);
  } else {
    Vibration.vibrate([0, ...timings]);
  }
}

class HapticsEngine {
  private lastActionMs = 0;
  private lastActionKey: string | null = null;

  // --- UI & Navigation (Light -> Medium) ---
  tap(): void {
    pulse(16, 65); // ultra-crisp micro click
  }

  toggle(): void {
    wave([18, 34, 24], [60, 0, 105]); // soft notch click
  }

  confirm(): void {
    wave([22, 42, 32], [85, 0, 175]); // rising confirmation
  }

  back(): void {
    wave([24, 34, 18], [135, 0, 65]); // gentle falling step
  }

  // --- Connection Lifecycle ---
  connected(): void {
    wave([22, 38, 28, 38, 42], [75, 0, 145, 0, 225]); // ascending 3-step lock
  }

  disconnected(): void {
    wave([45, 50, 32], [190, 0, 80]); // descending release
  }

  // --- Route Memory & Teaching ---
  landmarkSaved(): void {
    pulse(22, 95); // light calm breadcrumb tick
  }

  turnRecorded(turn: TurnEvent): void {
    if (turn === 'LEFT') wave([45, 65, 50], [185, 0, 215]);
    else if (turn === 'RIGHT') wave([145, 65, 48], [210, 0, 185]);
    else if (turn === 'TURNAROUND') wave([75, 55, 85, 55, 105], [185, 0, 220, 0, 255]);
  }

  routeSaved(): void {
    wave([28, 40, 32, 40, 38, 45, 95], [90, 0, 145, 0, 200, 0, 255]); // 4-step crescendo
  }

  routeDeleted(): void {
    wave([55, 45, 42, 45, 34], [220, 0, 140, 0, 70]); // firm descending fade
  }

  warning(): void {
    wave([115, 70, 115], [220, 0, 240]); // sharp alert pair
  }

  emergencyStop(): void {
    this.cancel();
    wave([180, 70, 180, 70, 240], [255, 0, 255, 0, 255]); // hard MAX triple stop
  }

  // --- Earphone-Free Guidance Vocabulary ---
  forAction(action: ActionKind): void {
    const now = Date.now();
    const cooldown =
      action === 'CONTINUE_STRAIGHT'
        ? 4500
        : action === 'PREPARE_LEFT' || action === 'PREPARE_RIGHT'
        ? 2400
        : 1700;

    if (action === this.lastActionKey && now - this.lastActionMs < cooldown) {
      return;
    }
    this.lastActionKey = action;
    this.lastActionMs = now;

    switch (action) {
      case 'CONTINUE_STRAIGHT':
        // Soft reassuring heartbeat (light)
        pulse(24, 72);
        break;
      case 'PREPARE_LEFT':
        // 2 gentle short nudges (light-medium)
        wave([32, 55, 36], [95, 0, 125]);
        break;
      case 'PREPARE_RIGHT':
        // Soft-to-medium dash nudge (distinct from left!)
        wave([28, 50, 85], [85, 0, 145]);
        break;
      case 'TURN_LEFT':
        // 2 sharp firm hits ("dit-dit", left)
        wave([60, 70, 68], [205, 0, 235]);
        break;
      case 'TURN_RIGHT':
        // 1 long firm + 1 sharp hit ("dah-dit", right)
        wave([165, 70, 58], [230, 0, 200]);
        break;
      case 'TURN_AROUND':
        // 3 escalating hard bursts (180° reverse!)
        wave([85, 60, 95, 60, 125], [190, 0, 225, 0, 255]);
        break;
      case 'ARRIVED':
        // Warm victorious cadence
        wave([50, 55, 50, 55, 42, 70, 210], [120, 0, 170, 0, 120, 0, 255]);
        break;
      case 'SLOW_DOWN_UNCERTAIN':
        // Soft cautious double-murmur
        wave([42, 70, 42], [95, 0, 95]);
        break;
      case 'STOP_OFF_ROUTE':
        // 2 hard warning punches
        wave([130, 75, 130], [255, 0, 255]);
        break;
      case 'STOP_OBSTACLE':
      case 'STOP_SENSOR_FAULT':
        // 3 urgent MAX alarm blasts
        wave([200, 70, 200, 70, 260], [255, 0, 255, 0, 255]);
        break;
    }
  }

  cancel(): void {
    if (NativeHaptics?.cancel) {
      NativeHaptics.cancel();
    } else {
      Vibration.cancel();
    }
  }
}

export const haptics = new HapticsEngine();
