import * as React from 'react';
import { Animated, ScrollView, StyleSheet, Text, TouchableOpacity, View, useWindowDimensions } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { Ionicons } from '@expo/vector-icons';
import { PRESETS, SOUND_BY_ID, sameMix } from '../sounds';
import { font, tap, textShadow } from '../theme';

function Row({ title, mix, active, onPress, onDelete }) {
  return (
    <TouchableOpacity style={[styles.row, active && styles.rowActive]} onPress={onPress}>
      <View style={styles.rowEmojis}>
        {Object.keys(mix)
          .slice(0, 3)
          .map((id) => (
            <Text key={id} style={styles.rowEmoji}>
              {SOUND_BY_ID[id]?.emoji}
            </Text>
          ))}
      </View>
      <View style={{ flex: 1 }}>
        <Text style={styles.rowTitle} numberOfLines={1}>
          {title}
        </Text>
        <Text style={styles.rowSub} numberOfLines={1}>
          {Object.keys(mix)
            .map((id) => SOUND_BY_ID[id]?.label)
            .join('・')}
        </Text>
      </View>
      {active && <Ionicons name="volume-medium" size={18} color="#fff" style={{ marginRight: onDelete ? 8 : 0 }} />}
      {onDelete && (
        <TouchableOpacity onPress={onDelete} hitSlop={10} accessibilityLabel={`${title}をお気に入りから削除`}>
          <Ionicons name="trash-outline" size={18} color="rgba(255,255,255,0.6)" />
        </TouchableOpacity>
      )}
    </TouchableOpacity>
  );
}

/** ミックス一覧（お気に入り＋おすすめ）。下部のリストアイコンから開く。 */
export default function MixesSheet({ style, insets, currentMix, favorites, onApply, onDelete, onClose }) {
  const { height } = useWindowDimensions();
  return (
    <Animated.View style={[StyleSheet.absoluteFill, styles.root, style]} pointerEvents="box-none">
      <LinearGradient
        pointerEvents="none"
        colors={['rgba(0,0,0,0.0)', 'rgba(0,0,0,0.62)', 'rgba(0,0,0,0.8)']}
        locations={[0, 0.2, 1]}
        style={[styles.gradient, { height: height * 0.86 }]}
      />
      <View style={[styles.sheet, { maxHeight: height * 0.72, paddingBottom: insets.bottom + 16 }]} onStartShouldSetResponder={() => true}>
        <View style={styles.header}>
          <Text style={styles.title}>ミックス</Text>
          <TouchableOpacity style={styles.close} onPress={onClose} accessibilityLabel="閉じる" hitSlop={10}>
            <Ionicons name="close" size={20} color="#fff" />
          </TouchableOpacity>
        </View>
        <View style={styles.divider} />
        <ScrollView style={{ width: '100%' }} contentContainerStyle={styles.list}>
          <Text style={styles.section}>お気に入り</Text>
          {favorites.length === 0 ? (
            <Text style={styles.empty}>
              <Ionicons name="heart-outline" size={13} color="rgba(255,255,255,0.6)" /> をタップすると、今鳴らしているミックスをここに保存できます
            </Text>
          ) : (
            favorites.map((f) => (
              <Row
                key={f.id}
                title={f.name}
                mix={f.mix}
                active={sameMix(f.mix, currentMix)}
                onPress={() => {
                  tap();
                  onApply(f.mix, f.name);
                }}
                onDelete={() => onDelete(f.id)}
              />
            ))
          )}
          <Text style={[styles.section, { marginTop: 22 }]}>おすすめ</Text>
          {PRESETS.map((p) => (
            <Row
              key={p.id}
              title={p.name}
              mix={p.mix}
              active={sameMix(p.mix, currentMix)}
              onPress={() => {
                tap();
                onApply(p.mix, p.name);
              }}
            />
          ))}
        </ScrollView>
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
  },
  sheet: {
    alignItems: 'center',
    paddingHorizontal: 24,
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
  list: {
    width: '100%',
    maxWidth: 480,
    alignSelf: 'center',
    paddingTop: 14,
    paddingBottom: 8,
  },
  section: {
    ...font,
    ...textShadow,
    color: 'rgba(255,255,255,0.65)',
    fontSize: 12,
    marginBottom: 8,
    letterSpacing: 1,
  },
  empty: {
    ...font,
    color: 'rgba(255,255,255,0.6)',
    fontSize: 13,
    lineHeight: 20,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 10,
    paddingHorizontal: 12,
    borderRadius: 14,
    marginBottom: 8,
    backgroundColor: 'rgba(255,255,255,0.08)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.06)',
  },
  rowActive: {
    backgroundColor: 'rgba(255,255,255,0.18)',
    borderColor: 'rgba(255,255,255,0.4)',
  },
  rowEmojis: {
    flexDirection: 'row',
    width: 74,
  },
  rowEmoji: {
    fontSize: 18,
    marginRight: 2,
  },
  rowTitle: {
    ...font,
    color: '#fff',
    fontSize: 15,
    fontWeight: '600',
  },
  rowSub: {
    ...font,
    color: 'rgba(255,255,255,0.6)',
    fontSize: 12,
    marginTop: 2,
  },
});
