import * as React from 'react';
import {
  Animated,
  PanResponder,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
  useWindowDimensions,
} from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { Ionicons } from '@expo/vector-icons';
import { FILTERS, SOUNDS, SOUND_BY_ID } from '../sounds';
import { font, tap } from '../theme';
import VolumeSlider from './VolumeSlider';

const COLS = 3;
const H_PAD = 20;
const GAP = 14;

function matches(sound, query) {
  if (!query) return true;
  const q = query.trim().toLowerCase();
  return sound.label.includes(q) || sound.keywords.some((k) => k.toLowerCase().includes(q));
}

/**
 * 下スワイプで上から降りてくるサウンドミキサー。
 * タップでオン/オフ、オンの音は下のスライダーで音量を調整。複数同時に鳴らせる。
 */
export default function SoundMixer({ style, insets, mix, onToggle, onVolume, onStopAll, onClose, focusSearch }) {
  const { width } = useWindowDimensions();
  const [filter, setFilter] = React.useState('all');
  const [query, setQuery] = React.useState('');
  const searchRef = React.useRef(null);

  React.useEffect(() => {
    if (focusSearch) {
      const t = setTimeout(() => searchRef.current?.focus(), 320);
      return () => clearTimeout(t);
    }
    return undefined;
  }, [focusSearch]);

  const contentWidth = Math.min(width, 520) - H_PAD * 2;
  const cell = Math.floor((contentWidth - GAP * (COLS - 1)) / COLS);
  const button = Math.min(cell - 8, 104);

  const list = SOUNDS.filter((s) => (filter === 'all' || s.tags.includes(filter)) && matches(s, query));
  const activeIds = Object.keys(mix);

  // 下の取っ手や見出しを上にスワイプすると閉じる
  const closeResponder = React.useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dy) > 10 && Math.abs(g.dy) > Math.abs(g.dx),
        onPanResponderRelease: (_, g) => {
          if (g.dy < -30) onClose();
        },
      }),
    [onClose]
  );

  return (
    <Animated.View style={[StyleSheet.absoluteFill, styles.root, style]}>
      <LinearGradient
        pointerEvents="none"
        colors={['rgba(13,25,41,0.94)', 'rgba(14,27,46,0.84)', 'rgba(6,13,24,0.92)']}
        locations={[0, 0.5, 1]}
        style={StyleSheet.absoluteFill}
      />
      <View style={[styles.inner, { paddingTop: insets.top + 14 }]}>
        <View style={styles.header} {...closeResponder.panHandlers}>
          <Text style={styles.title}>サウンドミキサー</Text>
          <TouchableOpacity style={styles.close} onPress={onClose} accessibilityLabel="閉じる" hitSlop={10}>
            <Ionicons name="close" size={20} color="#fff" />
          </TouchableOpacity>
        </View>

        <View style={styles.searchBox}>
          <Ionicons name="search" size={18} color="rgba(255,255,255,0.6)" />
          <TextInput
            ref={searchRef}
            value={query}
            onChangeText={setQuery}
            placeholder="サウンドを検索（例：あめ、海）"
            placeholderTextColor="rgba(255,255,255,0.45)"
            style={styles.searchInput}
            returnKeyType="search"
            autoCorrect={false}
          />
          {query ? (
            <TouchableOpacity onPress={() => setQuery('')} hitSlop={10} accessibilityLabel="検索をクリア">
              <Ionicons name="close-circle" size={18} color="rgba(255,255,255,0.6)" />
            </TouchableOpacity>
          ) : null}
        </View>

        <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.tabsScroll} contentContainerStyle={styles.tabs}>
          {FILTERS.map((f) => (
            <TouchableOpacity
              key={f.id}
              style={[styles.tab, filter === f.id && styles.tabActive]}
              onPress={() => {
                tap();
                setFilter(f.id);
              }}
            >
              <Text style={styles.tabText}>{f.label}</Text>
            </TouchableOpacity>
          ))}
        </ScrollView>

        <ScrollView style={styles.gridScroll} contentContainerStyle={[styles.grid, { width: contentWidth + H_PAD * 2 }]} keyboardShouldPersistTaps="handled">
          {list.map((s, i) => {
            const vol = mix[s.id];
            const on = vol != null;
            return (
              <View key={s.id} style={[styles.item, { width: cell, marginRight: (i + 1) % COLS === 0 ? 0 : GAP }]}>
                <Pressable
                  onPress={() => {
                    tap();
                    onToggle(s.id);
                  }}
                  accessibilityRole="switch"
                  accessibilityState={{ checked: on }}
                  accessibilityLabel={s.label}
                  style={({ pressed }) => [
                    styles.soundButton,
                    { width: button, height: button, borderRadius: button / 2 },
                    on && styles.soundButtonOn,
                    pressed && { transform: [{ scale: 0.95 }] },
                  ]}
                >
                  <Text style={[styles.emoji, { fontSize: Math.round(button * 0.4) }, !on && styles.emojiOff]}>{s.emoji}</Text>
                </Pressable>
                <Text style={[styles.label, s.label.length > 7 && styles.labelLong, on && styles.labelOn]} numberOfLines={1}>{s.label}</Text>
                <View style={{ opacity: on ? 1 : 0 }} pointerEvents={on ? 'auto' : 'none'}>
                  <VolumeSlider
                    value={on ? vol : 0}
                    width={Math.min(button, 96)}
                    onChange={(v) => onVolume(s.id, v)}
                    accessibilityLabel={`${s.label}の音量`}
                  />
                </View>
              </View>
            );
          })}
          {list.length === 0 && <Text style={styles.empty}>「{query}」に合うサウンドが見つかりませんでした</Text>}
        </ScrollView>

        <View style={[styles.footer, { paddingBottom: Math.max(insets.bottom, 12) }]} {...closeResponder.panHandlers}>
          {activeIds.length > 0 ? (
            <View style={styles.nowPlaying}>
              <Text style={styles.nowPlayingText} numberOfLines={1}>
                再生中　{activeIds.map((id) => SOUND_BY_ID[id].emoji).join(' ')}
              </Text>
              <TouchableOpacity style={styles.stopAll} onPress={onStopAll}>
                <Ionicons name="stop" size={12} color="#fff" />
                <Text style={styles.stopAllText}>すべて停止</Text>
              </TouchableOpacity>
            </View>
          ) : (
            <Text style={styles.hint}>好きな音をタップして重ねてみましょう</Text>
          )}
          <View style={styles.handle}>
            <Ionicons name="chevron-up" size={18} color="rgba(255,255,255,0.55)" />
            <Text style={styles.handleText}>上にスワイプで閉じる</Text>
          </View>
        </View>
      </View>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  root: {
    zIndex: 30,
  },
  inner: {
    flex: 1,
    alignItems: 'center',
  },
  header: {
    width: '100%',
    maxWidth: 520,
    paddingHorizontal: 24,
    height: 36,
    alignItems: 'center',
    justifyContent: 'center',
  },
  title: {
    ...font,
    color: '#fff',
    fontSize: 18,
    fontWeight: '600',
    opacity: 0.95,
  },
  close: {
    position: 'absolute',
    right: 24,
    width: 28,
    height: 28,
    borderRadius: 14,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(255,255,255,0.10)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.12)',
  },
  searchBox: {
    marginTop: 14,
    width: '100%',
    maxWidth: 520 - H_PAD * 2,
    paddingHorizontal: 14,
    height: 44,
    borderRadius: 12,
    backgroundColor: 'rgba(255,255,255,0.08)',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  searchInput: {
    ...font,
    flex: 1,
    color: '#fff',
    fontSize: 15,
    paddingVertical: 0,
    ...Platform.select({ web: { outlineStyle: 'none' }, default: {} }),
  },
  tabsScroll: {
    flexGrow: 0,
    marginTop: 14,
    width: '100%',
    maxWidth: 520,
  },
  tabs: {
    paddingHorizontal: H_PAD,
    gap: 8,
  },
  tab: {
    paddingVertical: 9,
    paddingHorizontal: 16,
    borderRadius: 20,
    backgroundColor: 'rgba(255,255,255,0.08)',
  },
  tabActive: {
    backgroundColor: 'rgba(255,255,255,0.2)',
  },
  tabText: {
    ...font,
    color: '#fff',
    fontSize: 14,
  },
  gridScroll: {
    flex: 1,
    width: '100%',
  },
  grid: {
    alignSelf: 'center',
    flexDirection: 'row',
    flexWrap: 'wrap',
    paddingHorizontal: H_PAD,
    paddingTop: 22,
    paddingBottom: 12,
  },
  item: {
    alignItems: 'center',
    marginBottom: 14,
  },
  soundButton: {
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(255,255,255,0.08)',
    borderWidth: 1.5,
    borderColor: 'rgba(255,255,255,0.06)',
  },
  soundButtonOn: {
    backgroundColor: 'rgba(255,255,255,0.22)',
    borderColor: 'rgba(255,255,255,0.65)',
    shadowColor: '#cfe3ff',
    shadowOpacity: 0.45,
    shadowRadius: 14,
    shadowOffset: { width: 0, height: 0 },
  },
  emoji: {
    textAlign: 'center',
  },
  emojiOff: {
    opacity: 0.85,
  },
  label: {
    ...font,
    marginTop: 10,
    color: 'rgba(255,255,255,0.8)',
    fontSize: 14,
  },
  labelLong: {
    fontSize: 12,
    lineHeight: 17,
  },
  labelOn: {
    color: '#fff',
    fontWeight: '600',
  },
  empty: {
    ...font,
    width: '100%',
    textAlign: 'center',
    color: 'rgba(255,255,255,0.6)',
    marginTop: 30,
  },
  footer: {
    width: '100%',
    maxWidth: 520,
    paddingHorizontal: H_PAD,
    paddingTop: 10,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: 'rgba(255,255,255,0.12)',
  },
  nowPlaying: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    minHeight: 34,
  },
  nowPlayingText: {
    ...font,
    color: '#fff',
    fontSize: 14,
    flex: 1,
    marginRight: 12,
  },
  stopAll: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingVertical: 7,
    paddingHorizontal: 12,
    borderRadius: 16,
    backgroundColor: 'rgba(255,255,255,0.12)',
  },
  stopAllText: {
    ...font,
    color: '#fff',
    fontSize: 13,
  },
  hint: {
    ...font,
    color: 'rgba(255,255,255,0.6)',
    fontSize: 13,
    textAlign: 'center',
    minHeight: 34,
    lineHeight: 34,
  },
  handle: {
    alignItems: 'center',
    paddingTop: 6,
    paddingBottom: 4,
  },
  handleText: {
    ...font,
    color: 'rgba(255,255,255,0.5)',
    fontSize: 11,
    marginTop: 1,
  },
});
