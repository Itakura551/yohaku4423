import * as React from 'react';
import { Animated, StyleSheet, Text } from 'react-native';
import { font } from '../theme';

/** 画面上部にふわっと出る短いお知らせ。 */
export function useToast() {
  const opacity = React.useRef(new Animated.Value(0)).current;
  const [message, setMessage] = React.useState('');
  const timer = React.useRef(null);

  const show = React.useCallback(
    (text, ms = 2200) => {
      clearTimeout(timer.current);
      setMessage(text);
      Animated.timing(opacity, { toValue: 1, duration: 180, useNativeDriver: true }).start();
      timer.current = setTimeout(() => {
        Animated.timing(opacity, { toValue: 0, duration: 260, useNativeDriver: true }).start();
      }, ms);
    },
    [opacity]
  );

  React.useEffect(() => () => clearTimeout(timer.current), []);

  return { show, message, opacity };
}

export function Toast({ toast, top }) {
  if (!toast.message) return null;
  return (
    <Animated.View pointerEvents="none" style={[styles.wrap, { top, opacity: toast.opacity }]}>
      <Text style={styles.text}>{toast.message}</Text>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    position: 'absolute',
    alignSelf: 'center',
    zIndex: 25, // パネルより上、サウンドミキサーより下
    paddingVertical: 9,
    paddingHorizontal: 18,
    borderRadius: 20,
    backgroundColor: 'rgba(20,24,30,0.72)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.14)',
  },
  text: {
    ...font,
    color: '#fff',
    fontSize: 14,
  },
});
