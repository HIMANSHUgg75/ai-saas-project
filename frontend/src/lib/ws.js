/**
 * lib/ws.js
 * =========
 * Tiny singleton WebSocket client with auto-reconnect + topic-based
 * subscribers. Used by EventLog and TraceContext to receive live
 * updates instead of polling.
 */

// Use the environment backend URL when available, otherwise fall back to local dev.
const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || "http://localhost:8001";

class StreamClient {
  constructor() {
    this.ws = null;
    // compute websocket URL safely even if BACKEND_URL is empty
    const base = BACKEND_URL || (typeof window !== "undefined" ? window.location.origin : "");
    this.url = base.replace(/^http/, "ws") + "/api/ws/stream";
    this.subs = new Map(); // type -> Set(handler)
    this.retry = 0;
    this.intentionalClose = false;
    this._connect();
  }

  _connect() {
    try {
      this.ws = new WebSocket(this.url);
    } catch (e) {
      this._scheduleReconnect();
      return;
    }

    this.ws.onopen = () => {
      this.retry = 0;
      // notify
      this._dispatch("__open__", {});
    };

    this.ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg && msg.type) this._dispatch(msg.type, msg);
      } catch { /* drop bad frame */ }
    };

    this.ws.onclose = () => {
      this._dispatch("__close__", {});
      if (!this.intentionalClose) this._scheduleReconnect();
    };

    this.ws.onerror = () => { /* let onclose handle reconnect */ };
  }

  _scheduleReconnect() {
    this.retry = Math.min(this.retry + 1, 6);
    const delay = Math.min(1000 * 2 ** this.retry, 15000);
    setTimeout(() => this._connect(), delay);
  }

  _dispatch(type, msg) {
    const set = this.subs.get(type);
    if (!set) return;
    set.forEach((h) => { try { h(msg); } catch { /* */ } });
  }

  on(type, handler) {
    if (!this.subs.has(type)) this.subs.set(type, new Set());
    this.subs.get(type).add(handler);
    return () => this.subs.get(type)?.delete(handler);
  }
}

let _instance = null;
export function getStream() {
  if (!_instance) _instance = new StreamClient();
  return _instance;
}
