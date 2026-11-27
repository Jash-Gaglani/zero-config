import { create } from "zustand";

export interface KV { key: string; value: string; enabled: boolean }
export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
export type ContentType = "application/json" | "application/xml";
export type PresetKind = "HAPPY_PATH" | "INVALID_PAYLOAD" | "UNAUTHORIZED_BOUNDARY";

export interface TesterRequest {
  api_id?: string | null;
  endpoint_id?: string | null;
  method: HttpMethod;
  url: string;
  query: KV[];
  headers: KV[];
  body?: string | null;
  content_type?: ContentType | null;
  timeout_ms?: number;
}

export interface TesterPreset {
  kind: PresetKind;
  label: string;
  description: string;
  expected_status: string;
  request: TesterRequest;
}

interface TesterState {
  request: TesterRequest | null;
  source: "manual" | "chatbot" | "docs" | "preset" | null;
  presets: TesterPreset[];
  activePreset: PresetKind | null;
  loadRequest: (r: TesterRequest, source: TesterState["source"]) => void;
  setPresets: (p: TesterPreset[]) => void;
  setActivePreset: (k: PresetKind | null) => void;
}

export const useTester = create<TesterState>((set) => ({
  request: null,
  source: null,
  presets: [],
  activePreset: null,
  loadRequest: (r, source) => set({ request: r, source, activePreset: null }),
  setPresets: (p) => set({ presets: p }),
  setActivePreset: (k) => set({ activePreset: k }),
}));
