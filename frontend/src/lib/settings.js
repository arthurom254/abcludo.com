import { useSyncExternalStore } from "react";
import { DEFAULT_RULES } from "./autopilot";

const KEY = "ludo-settings";
const defaults = { sound: true, autopilot: false, rules: DEFAULT_RULES };
let value = { ...defaults, ...JSON.parse(localStorage.getItem(KEY) ?? "{}") };
const listeners = new Set();

export const update = (patch) => {
  value = { ...value, ...patch };
  localStorage.setItem(KEY, JSON.stringify(value));
  listeners.forEach((l) => l());
};
export const getSettings = () => value;
export const useSettings = () =>
  useSyncExternalStore((cb) => (listeners.add(cb), () => listeners.delete(cb)), () => value);
