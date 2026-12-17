let hiddenEpoch = 0;
window.addEventListener("blur", () => hiddenEpoch++);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) hiddenEpoch++;
});

/// Calls `fn` with the ms from `start` to the next painted frame. Drops the
/// sample if the window hid first: rAF stalls while hidden, so it would
/// otherwise resolve on the next open and log the whole hidden span.
export function afterPaint(start: number, fn: (ms: number) => void) {
  const epoch = hiddenEpoch;
  requestAnimationFrame(() =>
    requestAnimationFrame(() => {
      if (epoch === hiddenEpoch) fn(performance.now() - start);
    }),
  );
}
