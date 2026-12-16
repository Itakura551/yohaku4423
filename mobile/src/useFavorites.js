import * as React from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { mixTitle, sameMix } from './sounds';

const KEY = 'yohaku.favorites.v1';

/** お気に入りミックス（端末内に保存） */
export function useFavorites() {
  const [favorites, setFavorites] = React.useState([]);

  React.useEffect(() => {
    AsyncStorage.getItem(KEY)
      .then((v) => {
        if (v) setFavorites(JSON.parse(v));
      })
      .catch(() => {});
  }, []);

  const update = React.useCallback((fn) => {
    setFavorites((prev) => {
      const next = fn(prev);
      AsyncStorage.setItem(KEY, JSON.stringify(next)).catch(() => {});
      return next;
    });
  }, []);

  const add = React.useCallback(
    (mix) => update((prev) => [{ id: String(Date.now()), name: mixTitle(mix), mix: { ...mix } }, ...prev]),
    [update]
  );

  const remove = React.useCallback((id) => update((prev) => prev.filter((f) => f.id !== id)), [update]);

  const find = React.useCallback((mix) => favorites.find((f) => sameMix(f.mix, mix)), [favorites]);

  return { favorites, add, remove, find };
}
