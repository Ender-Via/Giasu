"use client";

import { useEffect, useLayoutEffect, useRef } from "react";

const POSITION = "__giasuParentPosition";
let confirmLeave: (() => boolean) | undefined;

// Theo dõi từ layout, giữ state Next và không thêm entry giả vào lịch sử.
export function useParentHistoryTracking() {
  useEffect(() => {
    const history = window.history;
    const pushState = history.pushState;
    const replaceState = history.replaceState;
    let position: number = history.state?.[POSITION] ?? 0;
    let restoring = false;
    replaceState.call(history, { ...history.state, [POSITION]: position }, "");

    const push: History["pushState"] = function (data, unused, url) {
      const next = position + 1;
      pushState.call(history, { ...data, [POSITION]: next }, unused, url);
      position = next;
    };
    const replace: History["replaceState"] = function (data, unused, url) {
      replaceState.call(history, { ...data, [POSITION]: position }, unused, url);
    };
    history.pushState = push;
    history.replaceState = replace;

    function onPopState(event: PopStateEvent) {
      if (restoring) {
        event.stopImmediatePropagation();
        restoring = false;
        return;
      }
      // Entry trước khi vào cổng chưa có nhãn: Back ra khỏi cổng Phụ huynh.
      const target: number = event.state?.[POSITION] ?? position - 1;
      if (confirmLeave && !confirmLeave()) {
        event.stopImmediatePropagation();
        restoring = true;
        history.go(position - target);
        return;
      }
      position = target;
      if (event.state?.[POSITION] === undefined) {
        replaceState.call(history, { ...event.state, [POSITION]: target }, "");
      }
    }

    // Capture trước Next để giữ form khi hủy Back/Forward.
    window.addEventListener("popstate", onPopState, true);
    return () => {
      window.removeEventListener("popstate", onPopState, true);
      if (history.pushState === push) history.pushState = pushState;
      if (history.replaceState === replace) history.replaceState = replaceState;
    };
  }, []);
}

export function useParentHistoryGuard(shouldLeave: () => boolean) {
  const callback = useRef(shouldLeave);
  useLayoutEffect(() => { callback.current = shouldLeave; });
  useEffect(() => {
    const guard = () => callback.current();
    confirmLeave = guard;
    return () => {
      if (confirmLeave === guard) confirmLeave = undefined;
    };
  }, []);
}
