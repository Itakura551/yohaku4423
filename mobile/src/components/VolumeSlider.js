import * as React from 'react';
import { PanResponder, StyleSheet, View } from 'react-native';

/**
 * 細い音量スライダー。ネイティブ・Web で同じ見た目と操作感にするため自作。
 * 指を置いた位置にジャンプし、そのままドラッグで調整できる。
 */
export default function VolumeSlider({ value, onChange, width = 96, accessibilityLabel }) {
  const onChangeRef = React.useRef(onChange);
  onChangeRef.current = onChange;
  const valueRef = React.useRef(value);
  valueRef.current = value;
  const startValue = React.useRef(0);

  const clamp = (v) => Math.max(0, Math.min(1, v));

  const responder = React.useMemo(
    () =>
      PanResponder.create({
        onStartShouldSetPanResponder: () => true,
        onMoveShouldSetPanResponder: () => true,
        onPanResponderTerminationRequest: () => false,
        onShouldBlockNativeResponder: () => true,
        onPanResponderGrant: (e) => {
          const v = clamp(e.nativeEvent.locationX / width);
          startValue.current = v;
          onChangeRef.current(v);
        },
        onPanResponderMove: (_, g) => {
          onChangeRef.current(clamp(startValue.current + g.dx / width));
        },
      }),
    [width]
  );

  const pct = clamp(value);
  return (
    <View
      style={[styles.hit, { width }]}
      {...responder.panHandlers}
      accessible
      role="slider"
      accessibilityRole="adjustable"
      accessibilityLabel={accessibilityLabel}
      accessibilityValue={{ min: 0, max: 100, now: Math.round(pct * 100) }}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(pct * 100)}
      accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}
      onAccessibilityAction={(e) => {
        const step = e.nativeEvent.actionName === 'increment' ? 0.1 : -0.1;
        onChangeRef.current(clamp(valueRef.current + step));
      }}
    >
      <View pointerEvents="none" style={styles.track}>
        <View style={[styles.fill, { width: pct * width }]} />
      </View>
      <View pointerEvents="none" style={[styles.thumb, { left: pct * width - THUMB / 2 }]} />
    </View>
  );
}

const THUMB = 14;

const styles = StyleSheet.create({
  hit: {
    height: 28,
    justifyContent: 'center',
  },
  track: {
    height: 3,
    borderRadius: 2,
    backgroundColor: 'rgba(255,255,255,0.18)',
    overflow: 'hidden',
  },
  fill: {
    height: 3,
    backgroundColor: 'rgba(255,255,255,0.85)',
  },
  thumb: {
    position: 'absolute',
    top: (28 - THUMB) / 2,
    width: THUMB,
    height: THUMB,
    borderRadius: THUMB / 2,
    backgroundColor: '#fff',
    shadowColor: '#000',
    shadowOpacity: 0.3,
    shadowRadius: 3,
    shadowOffset: { width: 0, height: 1 },
    elevation: 2,
  },
});
