// one global, TktReact, holding the one react every plugin bundle shares, and htm so pages need no jsx build
import * as React from "react";
import * as ReactDOM from "react-dom";
import * as jsxRuntime from "react/jsx-runtime";
import { createRoot } from "react-dom/client";
import htm from "htm";

export { React, ReactDOM, jsxRuntime, createRoot };
export const html = htm.bind(React.createElement);

// the latest tkt.events matching filter, up to limit of them, oldest first; a new filter, by its json, starts the list afresh
export function useEvents(filter, limit = 50) {
  const key = typeof filter === "function" ? filter : JSON.stringify(filter || {});
  const store = React.useMemo(() => {
    let list = [];
    return {
      get: () => list,
      subscribe: (notify) => window.tkt.events.on(filter || {}, (e) => { list = list.concat([e]).slice(-limit); notify(); }),
    };
  }, [key, limit]);
  return React.useSyncExternalStore(store.subscribe, store.get);
}

// the latest tkt.event matching filter, or null before one comes
export function useEvent(filter) {
  const list = useEvents(filter, 1);
  return list.length ? list[0] : null;
}
