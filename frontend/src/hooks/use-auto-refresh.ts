"use client";

import { useEffect, useRef } from "react";

type UseAutoRefreshOptions = {
  enabled: boolean;
  intervalMs: number;
  onRefresh: () => void | Promise<void>;
  refreshWhenTabBecomesVisible?: boolean;
};

export function useAutoRefresh({
  enabled,
  intervalMs,
  onRefresh,
  refreshWhenTabBecomesVisible = true,
}: UseAutoRefreshOptions) {
  const refreshCallback = useRef(onRefresh);

  useEffect(() => {
    refreshCallback.current = onRefresh;
  }, [onRefresh]);

  useEffect(() => {
    if (!enabled || intervalMs <= 0) {
      return;
    }

    function refreshIfVisible() {
      if (document.visibilityState === "visible") {
        void refreshCallback.current();
      }
    }

    const timer = window.setInterval(
      refreshIfVisible,
      intervalMs,
    );

    function handleVisibilityChange() {
      if (
        refreshWhenTabBecomesVisible &&
        document.visibilityState === "visible"
      ) {
        void refreshCallback.current();
      }
    }

    document.addEventListener(
      "visibilitychange",
      handleVisibilityChange,
    );

    return () => {
      window.clearInterval(timer);

      document.removeEventListener(
        "visibilitychange",
        handleVisibilityChange,
      );
    };
  }, [
    enabled,
    intervalMs,
    refreshWhenTabBecomesVisible,
  ]);
}