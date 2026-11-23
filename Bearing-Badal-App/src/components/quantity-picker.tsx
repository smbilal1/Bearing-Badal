import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Animated, FlatList, Platform, Pressable, StyleSheet, TextInput, View, type NativeScrollEvent, type NativeSyntheticEvent } from "react-native";

import { Typography } from "@/components/typography";
import { validQuantity } from "@/features/demo/fixtures";
import { theme } from "@/theme/tokens";

const ITEM_WIDTH = 64;
const CENTER_INDEX = 12;
const CENTER_OFFSET = CENTER_INDEX * ITEM_WIDTH;
const MAX_QUANTITY = 100000;

type Props = {
  value: string;
  onChange: (value: string) => void;
  onScrollingChange: (scrolling: boolean) => void;
};

export function QuantityPicker({ value, onChange, onScrollingChange }: Props) {
  const list = useRef<FlatList<number | null>>(null);
  const gesture = useRef<{ quantity: number; offset: number } | null>(null);
  const settleTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [scrollX] = useState(() => new Animated.Value(CENTER_OFFSET));
  const [railWidth, setRailWidth] = useState(0);
  const [scrolling, setScrolling] = useState(false);
  const quantity = validQuantity(value) ?? 1;
  const values = Array.from({ length: CENTER_INDEX * 2 + 1 }, (_, index) => {
    const number = quantity + index - CENTER_INDEX;
    return number >= 1 && number <= MAX_QUANTITY ? number : null;
  });

  function clearSettleTimer() {
    if (settleTimer.current !== null) clearTimeout(settleTimer.current);
    settleTimer.current = null;
  }

  useEffect(() => () => {
    if (settleTimer.current !== null) clearTimeout(settleTimer.current);
  }, []);

  useLayoutEffect(() => {
    if (gesture.current || railWidth === 0) return;
    // Change the labels and reset their offset in the same commit, before paint.
    list.current?.scrollToOffset({ offset: CENTER_OFFSET, animated: false });
    scrollX.setValue(CENTER_OFFSET);
  }, [quantity, scrolling, railWidth, scrollX]);

  function beginScroll() {
    clearSettleTimer();
    if (gesture.current) return;
    // Keep the starting value fixed until this gesture settles.
    gesture.current = { quantity, offset: CENTER_OFFSET };
    setScrolling(true);
    onScrollingChange(true);
  }

  function finishScroll() {
    clearSettleTimer();
    const current = gesture.current;
    if (!current) return;
    gesture.current = null;
    const delta = Math.round((current.offset - CENTER_OFFSET) / ITEM_WIDTH);
    const next = Math.max(1, Math.min(MAX_QUANTITY, current.quantity + delta));
    if (next !== current.quantity) onChange(String(next));
    setScrolling(false);
    onScrollingChange(false);
  }

  function scheduleSettle() {
    clearSettleTimer();
    settleTimer.current = setTimeout(finishScroll, 180);
  }

  function choose(number: number) {
    clearSettleTimer();
    if (gesture.current) {
      gesture.current = null;
      setScrolling(false);
      onScrollingChange(false);
    }
    if (number !== quantity || value !== String(number)) onChange(String(number));
  }

  return (
    <View style={styles.control}>
      <Pressable accessibilityRole="button" accessibilityLabel="Decrease quantity" disabled={quantity <= 1} accessibilityState={{ disabled: quantity <= 1 }} onPress={() => choose(Math.max(1, quantity - 1))} style={[styles.stepButton, quantity <= 1 && styles.disabled]}>
        <Typography style={styles.stepGlyph}>−</Typography>
      </Pressable>
      <View style={styles.rail} onLayout={(event) => setRailWidth(event.nativeEvent.layout.width)}>
        <Animated.FlatList
          ref={list}
          testID="quantity-scroll"
          accessibilityLabel="Swipe horizontally to choose quantity"
          accessibilityHint="Swipe left to increase, right to decrease, or tap the center number to type."
          horizontal
          data={values}
          extraData={scrolling}
          // The editable center cell must keep its identity while its value changes.
          keyExtractor={(_, index) => String(index)}
          getItemLayout={(_, index) => ({ length: ITEM_WIDTH, offset: ITEM_WIDTH * index, index })}
          contentContainerStyle={{ paddingHorizontal: Math.max(0, (railWidth - ITEM_WIDTH) / 2) }}
          initialScrollIndex={CENTER_INDEX}
          snapToInterval={ITEM_WIDTH}
          decelerationRate="fast"
          bounces={false}
          removeClippedSubviews={false}
          initialNumToRender={CENTER_INDEX * 2 + 1}
          showsHorizontalScrollIndicator={false}
          keyboardShouldPersistTaps="always"
          keyboardDismissMode="none"
          scrollEventThrottle={16}
          onScrollBeginDrag={beginScroll}
          // Animated.event stores its listener for scroll events, rather than invoking it during render.
          // eslint-disable-next-line react-hooks/refs
          onScroll={Animated.event([{ nativeEvent: { contentOffset: { x: scrollX } } }], {
            useNativeDriver: Platform.OS !== "web",
            listener: (event: NativeSyntheticEvent<NativeScrollEvent>) => {
              const offset = event.nativeEvent.contentOffset.x;
              // Web does not emit the native drag/momentum callbacks.
              if (Platform.OS === "web" && Math.abs(offset - CENTER_OFFSET) > 0.5) beginScroll();
              if (!gesture.current) return;
              gesture.current.offset = offset;
              if (Platform.OS === "web") scheduleSettle();
            },
          })}
          onScrollEndDrag={(event) => {
            if (gesture.current) gesture.current.offset = event.nativeEvent.contentOffset.x;
            // Also settle short drags that produce no momentum event.
            scheduleSettle();
          }}
          onMomentumScrollBegin={clearSettleTimer}
          onMomentumScrollEnd={(event) => {
            if (gesture.current) gesture.current.offset = event.nativeEvent.contentOffset.x;
            finishScroll();
          }}
          renderItem={({ item, index }) => {
            if (item === null) return <View accessibilityElementsHidden style={styles.cell} />;
            const range = [(index - 1) * ITEM_WIDTH, index * ITEM_WIDTH, (index + 1) * ITEM_WIDTH];
            const emphasis = {
              opacity: scrollX.interpolate({ inputRange: range, outputRange: [0.32, 1, 0.32], extrapolate: "clamp" }),
              transform: [{ scale: scrollX.interpolate({ inputRange: range, outputRange: [0.68, 1, 0.68], extrapolate: "clamp" }) }],
            };
            const numberStyle = [styles.number, String(item).length > 3 && styles.smallInput, String(item).length > 5 && styles.longInput, emphasis];
            return index === CENTER_INDEX ? (
              <View style={styles.cell}>
                <Animated.Text accessible={false} style={[numberStyle, !scrolling && styles.hidden]}>{item}</Animated.Text>
                <TextInput
                  accessibilityLabel="Required quantity"
                  keyboardType="number-pad"
                  value={value}
                  onChangeText={(text) => onChange(text.replace(/[^0-9]/g, "").slice(0, 6))}
                  style={[styles.input, value.length > 3 && styles.smallInput, value.length > 5 && styles.longInput, scrolling && styles.hidden]}
                  selectTextOnFocus
                />
              </View>
            ) : (
              <Pressable accessibilityRole="button" accessibilityLabel={`Set quantity to ${item}`} onPress={() => choose(item)} style={styles.cell}>
                <Animated.Text testID={`quantity-label-${item}`} style={numberStyle}>{item}</Animated.Text>
              </Pressable>
            );
          }}
        />
        <View pointerEvents="none" style={[styles.marker, { left: (railWidth - ITEM_WIDTH) / 2 }]} />
      </View>
      <Pressable accessibilityRole="button" accessibilityLabel="Increase quantity" disabled={quantity >= MAX_QUANTITY} accessibilityState={{ disabled: quantity >= MAX_QUANTITY }} onPress={() => choose(Math.min(MAX_QUANTITY, quantity + 1))} style={[styles.stepButton, quantity >= MAX_QUANTITY && styles.disabled]}>
        <Typography style={styles.stepGlyph}>+</Typography>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  control: { width: "100%", height: 92, flexDirection: "row", alignItems: "center", gap: 8, borderRadius: 16, backgroundColor: theme.colors.background, paddingHorizontal: 8 },
  rail: { flex: 1, height: 72, overflow: "hidden", justifyContent: "center" },
  cell: { width: ITEM_WIDTH, height: 72, alignItems: "center", justifyContent: "center" },
  number: { width: ITEM_WIDTH, textAlign: "center", color: theme.colors.ink, fontFamily: theme.fonts.bold, fontSize: 32, lineHeight: 44, includeFontPadding: false },
  hidden: { opacity: 0 },
  marker: { position: "absolute", bottom: 6, width: ITEM_WIDTH, height: 2, backgroundColor: theme.colors.primary },
  stepButton: { width: 44, height: 46, borderRadius: 15, backgroundColor: theme.colors.primarySoft, alignItems: "center", justifyContent: "center" },
  disabled: { opacity: 0.4 },
  stepGlyph: { color: theme.colors.primary, fontSize: 25, lineHeight: 29, fontFamily: theme.fonts.medium },
  input: { position: "absolute", width: ITEM_WIDTH, height: 72, borderWidth: 0, backgroundColor: "transparent", outlineWidth: 0, outlineColor: "transparent", textAlign: "center", textAlignVertical: "center", color: theme.colors.ink, fontFamily: theme.fonts.bold, fontSize: 32, lineHeight: 44, includeFontPadding: false, padding: 0 },
  smallInput: { fontSize: 24 },
  longInput: { fontSize: 18 },
});
