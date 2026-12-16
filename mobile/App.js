import * as React from 'react';
import {
  AccessibilityInfo,
  Animated,
  AppState,
  Easing,
  PanResponder,
  Platform,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
  useWindowDimensions,
} from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { VideoView, useVideoPlayer } from 'expo-video';
import { LinearGradient } from 'expo-linear-gradient';
import { Ionicons } from '@expo/vector-icons';
import { SafeAreaProvider, useSafeAreaInsets } from 'react-native-safe-area-context';
import videoSource from './videoSource';
import { PRESETS, SOUND_BY_ID, mixTitle, sameMix } from './src/sounds';
import { useMixer } from './src/useMixer';
import { useTimer, formatTime } from './src/useTimer';
import { useFavorites } from './src/useFavorites';
import { playOneShot } from './src/audio/engine';
import { font, glass, tap, textShadow } from './src/theme';
import SoundMixer from './src/components/SoundMixer';
import TimerPanel from './src/components/TimerPanel';
import MixesSheet from './src/components/MixesSheet';
import { Toast, useToast } from './src/components/Toast';

const BELL = require('./assets/sounds/bell.m4a');

// Web 版の <video> は幅・高さが指定されず元の大きさ（1080×1920）で表示されてしまうので、
// 画面いっぱいに広げる（object-fit: cover で切り抜かれる）
if (Platform.OS === 'web' && typeof document !== 'undefined' && !document.getElementById('yohaku-video-fit')) {
  const style = document.createElement('style');
  style.id = 'yohaku-video-fit';
  style.textContent = 'video { width: 100% !important; height: 100% !important; }';
  document.head.appendChild(style);
}

export default function App() {
  return (
    <SafeAreaProvider>
      <Home />
    </SafeAreaProvider>
  );
}

/** 表示/非表示をアニメーションさせ、閉じ終わったら外す */
function usePresence(visible, { inMs = 240, outMs = 200 } = {}) {
  const anim = React.useRef(new Animated.Value(visible ? 1 : 0)).current;
  const [mounted, setMounted] = React.useState(visible);
  React.useEffect(() => {
    if (visible) {
      setMounted(true);
      Animated.timing(anim, { toValue: 1, duration: inMs, easing: Easing.out(Easing.cubic), useNativeDriver: true }).start();
    } else {
      Animated.timing(anim, { toValue: 0, duration: outMs, easing: Easing.in(Easing.cubic), useNativeDriver: true }).start(({ finished }) => {
        if (finished) setMounted(false);
      });
    }
  }, [visible, anim, inMs, outMs]);
  return { anim, mounted };
}

function Home() {
  const insets = useSafeAreaInsets();
  const { height: H } = useWindowDimensions();
  const mixer = useMixer();
  const favorites = useFavorites();
  const toast = useToast();

  const [controlsVisible, setControlsVisible] = React.useState(false);
  const [mixerOpen, setMixerOpen] = React.useState(false);
  const [focusSearch, setFocusSearch] = React.useState(false);
  const [panel, setPanel] = React.useState(null); // 'timer' | 'mixes' | null
  const [presetIndex, setPresetIndex] = React.useState(-1);
  const [hintVisible, setHintVisible] = React.useState(true);

  // ---- 背景映像 -----------------------------------------------------------
  const player = useVideoPlayer(videoSource, (p) => {
    p.loop = true;
    p.muted = true;
    p.audioMixingMode = 'mixWithOthers'; // 映像が環境音を止めないように
    p.keepScreenOnWhilePlaying = false; // 寝るときは普通に画面が消えるように
    p.play();
  });

  const playingRef = React.useRef(mixer.playing);
  playingRef.current = mixer.playing;

  React.useEffect(() => {
    try {
      if (mixer.playing) player.play();
      else player.pause();
    } catch (e) {
      // player not ready
    }
  }, [mixer.playing, player]);

  React.useEffect(() => {
    // 裏に回ったら映像だけ止める（環境音は鳴り続ける）
    const sub = AppState.addEventListener('change', (s) => {
      try {
        if (s === 'active') {
          if (playingRef.current) player.play();
        } else {
          player.pause();
        }
      } catch (e) {
        // ignore
      }
    });
    return () => sub.remove();
  }, [player]);

  // ---- タイマー ------------------------------------------------------------
  const wakeTimer = React.useRef(null);
  React.useEffect(() => () => clearInterval(wakeTimer.current), []);

  const handleTimerFinish = React.useCallback(
    (modeId) => {
      if (modeId === 'focus') {
        playOneShot(BELL, 0.9);
        toast.show('おつかれさまでした 🍵', 3500);
        mixer.fadeOutAndPause(6000);
      } else if (modeId === 'sleep') {
        mixer.fadeOutAndPause(60000);
      } else if (modeId === 'alarm') {
        // 風鈴のあと、鳥の声がだんだん大きくなる
        playOneShot(BELL, 1);
        toast.show('おはようございます ☀️', 4000);
        let v = 0.1;
        mixer.applyMix({ birds: v });
        clearInterval(wakeTimer.current);
        wakeTimer.current = setInterval(() => {
          v = Math.min(0.85, v + 0.025);
          mixer.setVolume('birds', v);
          if (v >= 0.85) clearInterval(wakeTimer.current);
        }, 1000);
      } else {
        toast.show('タイマーが終了しました', 3000);
        mixer.fadeOutAndPause(8000);
      }
    },
    [mixer, toast]
  );
  const timer = useTimer(handleTimerFinish);

  // ---- 操作 ----------------------------------------------------------------
  const hideHint = () => setHintVisible(false);
  React.useEffect(() => {
    const t = setTimeout(hideHint, 6500);
    return () => clearTimeout(t);
  }, []);

  const openMixer = React.useCallback((withSearch = false) => {
    hideHint();
    setFocusSearch(withSearch);
    setPanel(null);
    setMixerOpen(true);
  }, []);
  const closeMixer = React.useCallback(() => {
    setMixerOpen(false);
    setFocusSearch(false);
  }, []);

  const showControls = React.useCallback(() => {
    hideHint();
    setControlsVisible(true);
  }, []);

  // 読み上げ機能（VoiceOver / TalkBack）を使っている場合は、操作ボタンを最初から出しておく
  // （Web では判定できず常に true が返るので、スマホ版のみ）
  React.useEffect(() => {
    if (Platform.OS === 'web') return;
    AccessibilityInfo.isScreenReaderEnabled()
      .then((on) => {
        if (on) showControls();
      })
      .catch(() => {});
  }, [showControls]);

  const openPanel = (name) => {
    tap();
    setPanel(name);
  };
  const closePanel = React.useCallback(() => setPanel(null), []);

  const applyMix = (mix, name) => {
    mixer.applyMix(mix);
    if (name) toast.show(name);
  };

  const stepPreset = (dir) => {
    tap();
    const len = PRESETS.length;
    const i = presetIndex < 0 ? (dir > 0 ? 0 : len - 1) : (presetIndex + dir + len) % len;
    setPresetIndex(i);
    applyMix(PRESETS[i].mix, PRESETS[i].name);
  };

  const currentFavorite = favorites.find(mixer.mix);
  const toggleFavorite = () => {
    tap();
    if (mixer.activeCount === 0) {
      toast.show('サウンドを選ぶと、お気に入りに保存できます');
    } else if (currentFavorite) {
      favorites.remove(currentFavorite.id);
      toast.show('お気に入りから外しました');
    } else {
      favorites.add(mixer.mix);
      toast.show('お気に入りに保存しました ♡');
    }
  };

  const mixName =
    mixer.activeCount === 0
      ? null
      : PRESETS.find((p) => sameMix(p.mix, mixer.mix))?.name ?? currentFavorite?.name ?? mixTitle(mixer.mix);

  const onBackgroundPress = () => {
    hideHint();
    if (panel) setPanel(null);
    else setControlsVisible((v) => !v);
  };

  // 画面全体のタッチ：
  //   タップ → 操作ボタンの表示/非表示（パネル表示中は閉じる）
  //   上スワイプ → 操作ボタン、下スワイプ → サウンドミキサー
  //   パネル表示中は下スワイプで閉じる
  const live = React.useRef({});
  live.current = {
    mixerOpen,
    panel,
    openMixer,
    closeMixer,
    showControls,
    closePanel,
    onBackgroundPress,
    togglePlay: mixer.togglePlay,
    hideControls: () => setControlsVisible(false),
  };
  const fired = React.useRef(false);
  const pan = React.useRef(
    PanResponder.create({
      // ボタンなどが反応しなかった場所のタッチは、ここで受け取る
      onStartShouldSetPanResponder: () => !live.current.mixerOpen,
      onMoveShouldSetPanResponder: (_, g) =>
        !live.current.mixerOpen && live.current.panel !== 'mixes' && Math.abs(g.dy) > 12 && Math.abs(g.dy) > Math.abs(g.dx) * 1.2,
      onPanResponderGrant: () => {
        fired.current = false;
      },
      onPanResponderRelease: (_, g) => {
        if (!fired.current && Math.abs(g.dx) < 10 && Math.abs(g.dy) < 10) live.current.onBackgroundPress();
      },
      onPanResponderMove: (_, g) => {
        if (fired.current) return;
        const s = live.current;
        if (s.panel) {
          if (g.dy > 40) {
            fired.current = true;
            s.closePanel();
          }
          return;
        }
        if (g.dy > 28) {
          fired.current = true;
          s.openMixer();
        } else if (g.dy < -20) {
          fired.current = true;
          s.showControls();
        }
      },
    })
  ).current;

  // PC のブラウザ用：マウスホイールとキーボードでも操作できるように
  React.useEffect(() => {
    if (Platform.OS !== 'web' || typeof window === 'undefined') return undefined;
    let last = 0;
    const onWheel = (e) => {
      const s = live.current;
      const now = Date.now();
      if (s.mixerOpen || now - last < 700) return;
      if (s.panel) {
        if (s.panel === 'timer' && e.deltaY < -25) {
          last = now;
          s.closePanel();
        }
        return;
      }
      if (e.deltaY < -25) {
        last = now;
        s.openMixer();
      } else if (e.deltaY > 25) {
        last = now;
        s.showControls();
      }
    };
    const onKey = (e) => {
      const s = live.current;
      if (e.key === 'Escape') {
        if (s.mixerOpen) s.closeMixer();
        else if (s.panel) s.closePanel();
        else s.hideControls();
        return;
      }
      if (e.target && e.target.tagName === 'INPUT') return;
      if (e.key === 'ArrowDown' && !s.mixerOpen) s.openMixer();
      else if (e.key === 'ArrowUp') {
        if (s.mixerOpen) s.closeMixer();
        else s.showControls();
      } else if (e.key === ' ' && !s.mixerOpen) {
        e.preventDefault();
        s.togglePlay();
      }
    };
    window.addEventListener('wheel', onWheel, { passive: true });
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('wheel', onWheel);
      window.removeEventListener('keydown', onKey);
    };
  }, []);

  // ---- アニメーション ------------------------------------------------------
  const controlsShown = controlsVisible && !panel && !mixerOpen;
  const controls = usePresence(controlsShown, { inMs: 220, outMs: 220 });
  const mixerP = usePresence(mixerOpen, { inMs: 300, outMs: 260 });
  const timerP = usePresence(panel === 'timer');
  const mixesP = usePresence(panel === 'mixes');
  const hint = usePresence(hintVisible && !mixerOpen && !panel && !controlsVisible, { inMs: 600, outMs: 500 });

  const slideUp = (anim) => ({
    opacity: anim,
    transform: [{ translateY: anim.interpolate({ inputRange: [0, 1], outputRange: [40, 0] }) }],
  });

  const OVERLAY_HEIGHT = Math.round(H * 0.54);
  const timerBadge = timer.status !== 'idle';

  return (
    <View style={styles.container} {...pan.panHandlers}>
      <StatusBar style="light" />
      <VideoView
        player={player}
        style={StyleSheet.absoluteFill}
        contentFit="cover"
        nativeControls={false}
        allowsPictureInPicture={false}
        playsInline
        pointerEvents="none"
      />

      <Text style={[styles.brand, { top: insets.top + 16 }]} pointerEvents="none">
        Yohaku
      </Text>

      {/* 右上：タイマー残り時間・再生中のサウンド */}
      <View style={[styles.badges, { top: insets.top + 10 }]} pointerEvents="box-none">
        {mixer.activeCount > 0 && (
          <TouchableOpacity style={styles.badge} onPress={() => openMixer()} accessibilityLabel="サウンドミキサーを開く">
            <Text style={styles.badgeText}>
              {Object.keys(mixer.mix)
                .slice(0, 4)
                .map((id) => SOUND_BY_ID[id].emoji)
                .join(' ')}
            </Text>
          </TouchableOpacity>
        )}
        {timerBadge && (
          <TouchableOpacity style={styles.badge} onPress={() => openPanel('timer')} accessibilityLabel="タイマーを開く">
            <Ionicons name={timer.status === 'running' ? timer.mode.icon : 'pause'} size={13} color="#fff" />
            <Text style={[styles.badgeText, styles.badgeNum]}>{formatTime(timer.remaining)}</Text>
          </TouchableOpacity>
        )}
      </View>

      {/* はじめのヒント */}
      {hint.mounted && (
        <Animated.View pointerEvents="none" style={[styles.hintWrap, { bottom: insets.bottom + 40, opacity: hint.anim }]}>
          <Text style={styles.hintText}>↑ スワイプで操作　・　↓ スワイプでサウンド</Text>
        </Animated.View>
      )}

      {/* 影＋操作UI（上スワイプ） */}
      {controls.mounted && (
        <Animated.View style={[styles.overlayWrap, { opacity: controls.anim }]} pointerEvents={controlsShown ? 'box-none' : 'none'}>
          {/* 画面全体のグラデーション影 */}
          <LinearGradient
            pointerEvents="none"
            colors={['rgba(0,0,0,0.0)', 'rgba(0,0,0,0.20)', 'rgba(0,0,0,0.20)', 'rgba(0,0,0,0.0)']}
            locations={[0, 0.58, 0.78, 1]}
            style={[styles.overlayGradient, { height: OVERLAY_HEIGHT }]}
          />
          {/* アイコン行用の下部影 */}
          <LinearGradient
            pointerEvents="none"
            colors={['rgba(0,0,0,0.18)', 'rgba(0,0,0,0.0)']}
            locations={[0, 1]}
            style={[styles.bottomShadow, { height: Math.round(OVERLAY_HEIGHT * 0.6) }]}
          />

          <Text style={[styles.mixName, { bottom: Math.round(OVERLAY_HEIGHT * 0.3) + 98 }]} numberOfLines={1}>
            {mixName ?? '下にスワイプしてサウンドを選ぶ'}
          </Text>

          {/* 再生コントロール（中央）：⏮ ⏭ はおすすめミックスの切り替え */}
          <View style={[styles.controlsRow, { bottom: Math.round(OVERLAY_HEIGHT * 0.3) }]}>
            <TouchableOpacity style={styles.sideButton} onPress={() => stepPreset(-1)} accessibilityLabel="前のミックス">
              <Ionicons name="play-skip-back" size={24} color="#fff" />
            </TouchableOpacity>
            <TouchableOpacity
              style={styles.playButton}
              onPress={() => {
                tap();
                mixer.togglePlay();
              }}
              accessibilityLabel={mixer.playing ? '一時停止' : '再生'}
            >
              <Ionicons name={mixer.playing ? 'pause' : 'play'} size={30} color="#fff" style={textShadow} />
            </TouchableOpacity>
            <TouchableOpacity style={styles.sideButton} onPress={() => stepPreset(1)} accessibilityLabel="次のミックス">
              <Ionicons name="play-skip-forward" size={24} color="#fff" />
            </TouchableOpacity>
          </View>

          {/* 下部の小アイコン群 */}
          <View style={[styles.bottomRow, { bottom: Math.max(56, insets.bottom + 28) }]}>
            <TouchableOpacity style={styles.smallCircle} onPress={() => openMixer(true)} accessibilityLabel="サウンドを検索">
              <Ionicons name="search" size={22} color="#fff" />
            </TouchableOpacity>
            <TouchableOpacity style={styles.smallCircle} onPress={() => openPanel('timer')} accessibilityLabel="タイマー">
              <Ionicons name="time-outline" size={22} color="#fff" />
            </TouchableOpacity>
            <TouchableOpacity style={styles.smallCircle} onPress={() => openPanel('mixes')} accessibilityLabel="ミックス一覧">
              <Ionicons name="list" size={22} color="#fff" />
            </TouchableOpacity>
            <TouchableOpacity style={styles.smallCircle} onPress={toggleFavorite} accessibilityLabel="お気に入り">
              <Ionicons name={currentFavorite ? 'heart' : 'heart-outline'} size={22} color={currentFavorite ? '#ff9db0' : '#fff'} />
            </TouchableOpacity>
          </View>
        </Animated.View>
      )}

      {timerP.mounted && <TimerPanel style={slideUp(timerP.anim)} insets={insets} timer={timer} onClose={closePanel} />}

      {mixesP.mounted && (
        <MixesSheet
          style={slideUp(mixesP.anim)}
          insets={insets}
          currentMix={mixer.mix}
          favorites={favorites.favorites}
          onApply={applyMix}
          onDelete={favorites.remove}
          onClose={closePanel}
        />
      )}

      {mixerP.mounted && (
        <SoundMixer
          style={{
            opacity: mixerP.anim,
            transform: [{ translateY: mixerP.anim.interpolate({ inputRange: [0, 1], outputRange: [-H, 0] }) }],
          }}
          insets={insets}
          mix={mixer.mix}
          onToggle={mixer.toggle}
          onVolume={mixer.setVolume}
          onStopAll={mixer.stopAll}
          onClose={closeMixer}
          focusSearch={focusSearch}
        />
      )}

      <Toast toast={toast} top={insets.top + 52} />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#000',
    overflow: 'hidden',
  },
  brand: {
    ...font,
    position: 'absolute',
    left: 16,
    zIndex: 5,
    color: '#fff',
    fontWeight: '600',
    letterSpacing: 1,
    textShadowColor: 'rgba(0,0,0,0.6)',
    textShadowOffset: { width: 0, height: 1 },
    textShadowRadius: 2,
  },
  badges: {
    position: 'absolute',
    right: 12,
    zIndex: 5,
    flexDirection: 'row',
    gap: 8,
  },
  badge: {
    ...glass,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    height: 30,
    paddingHorizontal: 11,
    borderRadius: 15,
    backgroundColor: 'rgba(0,0,0,0.25)',
  },
  badgeText: {
    ...font,
    color: '#fff',
    fontSize: 13,
  },
  badgeNum: {
    fontVariant: ['tabular-nums'],
  },
  hintWrap: {
    position: 'absolute',
    alignSelf: 'center',
    zIndex: 5,
  },
  hintText: {
    ...font,
    ...textShadow,
    color: 'rgba(255,255,255,0.85)',
    fontSize: 13,
    letterSpacing: 0.5,
  },
  overlayWrap: {
    ...StyleSheet.absoluteFillObject,
    zIndex: 10,
  },
  overlayGradient: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
  },
  bottomShadow: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
  },
  mixName: {
    ...font,
    ...textShadow,
    position: 'absolute',
    left: 32,
    right: 32,
    textAlign: 'center',
    color: 'rgba(255,255,255,0.9)',
    fontSize: 15,
    letterSpacing: 1,
  },
  controlsRow: {
    position: 'absolute',
    width: '100%',
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
  },
  playButton: {
    width: 80,
    height: 80,
    borderRadius: 40,
    marginHorizontal: 24,
    backgroundColor: 'rgba(255,255,255,0.18)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.16)',
    justifyContent: 'center',
    alignItems: 'center',
  },
  sideButton: {
    width: 54,
    height: 54,
    borderRadius: 27,
    marginHorizontal: 20,
    backgroundColor: 'rgba(255,255,255,0.14)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.12)',
    justifyContent: 'center',
    alignItems: 'center',
  },
  bottomRow: {
    position: 'absolute',
    left: 24,
    right: 24,
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  smallCircle: {
    ...glass,
    width: 44,
    height: 44,
    borderRadius: 22,
    justifyContent: 'center',
    alignItems: 'center',
  },
});
