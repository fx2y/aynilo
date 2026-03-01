"use client";

import { useReducer, useCallback, useEffect } from "react";
import { ToastActionElement, type ToastProps } from "@/components/ui/toast";

const TOAST_LIMIT = 3;
// Delay before actually removing dismissed toasts from state (ms)
const TOAST_REMOVE_DELAY = 1_000_000;

type ToasterToast = ToastProps & {
  id: string;
  title?: React.ReactNode;
  description?: React.ReactNode;
  action?: ToastActionElement;
};

type Action =
  | { type: "ADD_TOAST"; toast: ToasterToast }
  | { type: "UPDATE_TOAST"; toast: Partial<ToasterToast> }
  | { type: "DISMISS_TOAST"; toastId?: string }
  | { type: "REMOVE_TOAST"; toastId?: string };

interface State { toasts: ToasterToast[] }

// Timeout registry for deferred remove (DISMISS → REMOVE after TOAST_REMOVE_DELAY)
const toastTimeouts = new Map<string, ReturnType<typeof setTimeout>>();

function scheduleRemove(id: string) {
  if (toastTimeouts.has(id)) return;
  toastTimeouts.set(id, setTimeout(() => {
    toastTimeouts.delete(id);
    globalDispatch({ type: "REMOVE_TOAST", toastId: id });
  }, TOAST_REMOVE_DELAY));
}

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case "ADD_TOAST":
      return { ...state, toasts: [action.toast, ...state.toasts].slice(0, TOAST_LIMIT) };
    case "UPDATE_TOAST":
      return { ...state, toasts: state.toasts.map((t) => t.id === action.toast.id ? { ...t, ...action.toast } : t) };
    case "DISMISS_TOAST":
      return { ...state, toasts: state.toasts.map((t) => t.id === action.toastId || !action.toastId ? { ...t, open: false } : t) };
    case "REMOVE_TOAST":
      return !action.toastId ? { ...state, toasts: [] } : { ...state, toasts: state.toasts.filter((t) => t.id !== action.toastId) };
  }
}

let count = 0;
function genId() { count = (count + 1) % Number.MAX_SAFE_INTEGER; return count.toString(); }

type Listener = (state: State) => void;
const listeners: Listener[] = [];
let memoryState: State = { toasts: [] };

function globalDispatch(action: Action) {
  memoryState = reducer(memoryState, action);
  if (action.type === "DISMISS_TOAST") {
    const ids = action.toastId ? [action.toastId] : memoryState.toasts.map((t) => t.id);
    ids.forEach(scheduleRemove);
  }
  listeners.forEach((l) => l(memoryState));
}

type Toast = Omit<ToasterToast, "id">;

function toast(props: Toast) {
  const id = genId();
  const dismiss = () => globalDispatch({ type: "DISMISS_TOAST", toastId: id });
  globalDispatch({ type: "ADD_TOAST", toast: { ...props, id, open: true, onOpenChange: (o) => { if (!o) dismiss(); } } });
  return { id, dismiss, update: (p: ToasterToast) => globalDispatch({ type: "UPDATE_TOAST", toast: { ...p, id } }) };
}

function useToast() {
  const [state, setState] = useReducer(reducer, memoryState);

  useEffect(() => {
    const listener: Listener = (s) => { setState(s as unknown as Action); };
    listeners.push(listener);
    return () => { const i = listeners.indexOf(listener); if (i > -1) listeners.splice(i, 1); };
  }, []);

  const dismiss = useCallback((toastId?: string) => globalDispatch({ type: "DISMISS_TOAST", toastId }), []);
  return { ...state, toast, dismiss };
}

export { useToast, toast };
