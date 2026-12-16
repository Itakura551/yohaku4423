import * as React from 'react';
import { Animated, ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { Ionicons } from '@expo/vector-icons';
import { TIMER_MODES, formatTime } from '../useTimer';
import { font, glass, tap, textShadow } from '../theme';

/**
 * タイマーパネル（下部の時計アイコンから開く）。
 * 4 つのモード（タイマー / 集中 / おやすみ / アラーム）と時間を選んでスタート。
 */
export default function TimerPanel({ style, insets, timer, onClose }) {
  const { mode, remaining, status, durationSec } = timer;
  const running = status === 'running';
  const idle = status === 'idle';

  return (
    <Animated.View style={[StyleSheet.absoluteFill, styles.root, style]} pointerEvents="box-none">
      <LinearGradient
        pointerEvents="none"
        colors={['rgba(0,0,0,0.0)', 'rgba(0,0,0,0.48)', 'rgba(0,0,0,0.64)', 'rgba(0,0,0,0.72)']}
        locations={[0, 0.25, 0.6, 1]}
        style={styles.gradient}
      />
      {/* 余白をタップしても閉じないように、タッチをここで受け止める */}
      <View style={[styles.content, { paddingBottom: insets.bottom + 26 }]} onStartShouldSetResponder={() => true}>
        <View style={styles.header}>
          <Text style={styles.title}>{mode.label}</Text>
          <TouchableOpacity style={styles.close} onPress={onClose} accessibilityLabel="閉じる" hitSlop={10}>
            <Ionicons name="close" size={20} color="#fff" style={textShadow} />
          </TouchableOpacity>
        </View>
        <View style={styles.divider} />

        <View style={styles.modes}>
          {TIMER_MODES.map((m) => {
            const active = m.id === mode.id;
            return (
              <TouchableOpacity
                key={m.id}
                style={styles.modeItem}
                onPress={() => {
                  tap();
                  timer.selectMode(m.id);
                }}
                accessibilityRole="tab"
                accessibilityState={{ selected: active }}
                accessibilityLabel={m.label}
              >
                <View style={[styles.modeCircle, active && styles.modeCircleActive]}>
                  <Ionicons name={m.icon} size={22} color="#fff" style={textShadow} />
                </View>
                <Text style={[styles.modeLabel, active && styles.modeLabelActive]}>{m.label}</Text>
              </TouchableOpacity>
            );
          })}
        </View>

        <Text style={styles.bigClock} accessibilityRole="timer">
          {formatTime(remaining)}
        </Text>
        <Text style={styles.status}>{running ? '残り時間' : status === 'paused' ? '一時停止中' : ' '}</Text>

        {idle ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.chipsScroll} contentContainerStyle={styles.chips}>
            {mode.durations.map((min) => {
              const sel = durationSec === min * 60;
              return (
                <TouchableOpacity
                  key={min}
                  style={[styles.chip, sel && styles.chipActive]}
                  onPress={() => {
                    tap();
                    timer.selectDuration(min);
                  }}
                >
                  <Text style={[styles.chipText, sel && styles.chipTextActive]}>{min >= 60 && min % 60 === 0 ? `${min / 60}時間` : `${min}分`}</Text>
                </TouchableOpacity>
              );
            })}
          </ScrollView>
        ) : (
          <View style={styles.chipsPlaceholder} />
        )}

        <View style={styles.controls}>
          <TouchableOpacity
            style={[styles.resetButton, idle && { opacity: 0.35 }]}
            disabled={idle}
            onPress={() => {
              tap();
              timer.reset();
            }}
            accessibilityLabel="リセット"
          >
            <Ionicons name="refresh" size={20} color="#fff" />
          </TouchableOpacity>
          <TouchableOpacity
            style={styles.startButton}
            onPress={() => {
              tap();
              if (running) timer.pause();
              else timer.start();
            }}
          >
            <Ionicons name={running ? 'pause' : 'play'} size={18} color="#fff" />
            <Text style={styles.startText}>{running ? '一時停止' : status === 'paused' ? '再開' : 'スタート'}</Text>
          </TouchableOpacity>
          <View style={styles.resetButtonSpacer} />
        </View>

        <Text style={styles.hint}>{mode.hint}</Text>
      </View>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  root: {
    zIndex: 20,
    justifyContent: 'flex-end',
  },
  gradient: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    height: '74%',
  },
  content: {
    paddingHorizontal: 24,
    alignItems: 'center',
  },
  header: {
    width: '100%',
    maxWidth: 480,
    height: 30,
    alignItems: 'center',
    justifyContent: 'center',
  },
  title: {
    ...font,
    ...textShadow,
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
    opacity: 0.92,
  },
  close: {
    position: 'absolute',
    right: 0,
    width: 28,
    height: 28,
    borderRadius: 14,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(255,255,255,0.10)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.12)',
  },
  divider: {
    width: '100%',
    maxWidth: 480,
    height: 1,
    marginTop: 10,
    backgroundColor: 'rgba(255,255,255,0.18)',
  },
  modes: {
    width: '100%',
    maxWidth: 420,
    marginTop: 18,
    flexDirection: 'row',
    justifyContent: 'space-around',
  },
  modeItem: {
    alignItems: 'center',
    minWidth: 64,
  },
  modeCircle: {
    ...glass,
    width: 44,
    height: 44,
    borderRadius: 22,
    alignItems: 'center',
    justifyContent: 'center',
  },
  modeCircleActive: {
    backgroundColor: 'rgba(255,255,255,0.28)',
    borderColor: 'rgba(255,255,255,0.6)',
  },
  modeLabel: {
    ...font,
    ...textShadow,
    marginTop: 6,
    color: 'rgba(255,255,255,0.7)',
    fontSize: 12,
  },
  modeLabelActive: {
    color: '#fff',
    fontWeight: '600',
  },
  bigClock: {
    ...textShadow,
    marginTop: 22,
    color: '#fff',
    fontSize: 64,
    letterSpacing: 2,
    fontWeight: '200',
    fontVariant: ['tabular-nums'],
  },
  status: {
    ...font,
    ...textShadow,
    color: 'rgba(255,255,255,0.7)',
    fontSize: 12,
    marginTop: 2,
  },
  chipsScroll: {
    flexGrow: 0,
    marginTop: 18,
    maxWidth: '100%',
  },
  chips: {
    gap: 8,
    paddingHorizontal: 4,
  },
  chipsPlaceholder: {
    height: 36,
    marginTop: 18,
  },
  chip: {
    ...glass,
    height: 36,
    paddingHorizontal: 14,
    borderRadius: 18,
    justifyContent: 'center',
  },
  chipActive: {
    backgroundColor: 'rgba(255,255,255,0.9)',
    borderColor: 'rgba(255,255,255,0.9)',
  },
  chipText: {
    ...font,
    color: '#fff',
    fontSize: 14,
  },
  chipTextActive: {
    color: '#111',
    fontWeight: '600',
  },
  controls: {
    marginTop: 20,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 18,
  },
  resetButton: {
    ...glass,
    width: 48,
    height: 48,
    borderRadius: 24,
    alignItems: 'center',
    justifyContent: 'center',
  },
  resetButtonSpacer: {
    width: 48,
  },
  startButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    height: 52,
    minWidth: 150,
    paddingHorizontal: 28,
    borderRadius: 26,
    backgroundColor: 'rgba(255,255,255,0.22)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.35)',
  },
  startText: {
    ...font,
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
  hint: {
    ...font,
    ...textShadow,
    marginTop: 16,
    color: 'rgba(255,255,255,0.72)',
    fontSize: 12,
    textAlign: 'center',
    maxWidth: 360,
    lineHeight: 18,
  },
});
