import * as Speech from 'expo-speech';
import { Priority, UserAction } from '../vxn/contracts';

const RANK: Record<Priority, number> = {
  FAULT: 3,
  SAFETY: 2,
  ROUTE: 1,
};

/**
 * 3-Channel Priority Speech Arbiter for bone-conduction earphones.
 * Order: P1 FAULT > P2 SAFETY (V2 ToF) > P3 ROUTE.
 * Immediately flushes outdated queued speech when higher priority arrives.
 */
export class SpeechArbiter {
  private currentPriority: Priority | null = null;
  private enabled = true;

  setEnabled(on: boolean): void {
    this.enabled = on;
    if (!on) this.cancelAll();
  }

  speakAction(action: UserAction): void {
    if (!this.enabled || !action.shouldSpeak) return;
    this.speak(action.spoken, action.priority);
  }

  speak(text: string, priority: Priority = 'ROUTE'): void {
    if (!this.enabled) return;
    const incomingRank = RANK[priority];
    const activeRank = this.currentPriority ? RANK[this.currentPriority] : 0;
    if (incomingRank >= activeRank) {
      Speech.stop();
    }
    this.currentPriority = priority;
    Speech.speak(text, {
      language: 'en-US',
      rate: 1.0,
      pitch: 1.0,
      onDone: () => {
        if (this.currentPriority === priority) this.currentPriority = null;
      },
      onStopped: () => {
        this.currentPriority = null;
      },
    });
  }

  cancelAll(): void {
    this.currentPriority = null;
    Speech.stop();
  }
}
