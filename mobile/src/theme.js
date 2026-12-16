import { Platform } from 'react-native';
import * as Haptics from 'expo-haptics';

// 透けたガラスのような丸ボタン（既存デザインの値を踏襲）
export const glass = {
  backgroundColor: 'rgba(255,255,255,0.12)',
  borderWidth: 1,
  borderColor: 'rgba(255,255,255,0.12)',
};

export const textShadow = {
  textShadowColor: 'rgba(0,0,0,0.5)',
  textShadowOffset: { width: 0, height: 2 },
  textShadowRadius: 6,
};

export const font = Platform.select({
  ios: { fontFamily: 'Hiragino Sans' },
  web: { fontFamily: 'system-ui, -apple-system, "Hiragino Kaku Gothic ProN", "Noto Sans JP", "Yu Gothic", Meiryo, sans-serif' },
  default: {},
});

/** 軽い触覚フィードバック（Web では何もしない） */
export function tap() {
  if (Platform.OS === 'web') return;
  Haptics.selectionAsync().catch(() => {});
}
