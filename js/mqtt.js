// MQTT 接入层：公共 broker（WebSocket）优先，全部失败时回退本地模拟（分工表风险兜底）
// 模拟模式下 publish 会本地回环给订阅者，保证演示不中断。
(function (global) {
  const CANDIDATES = [
    "wss://broker.emqx.io:8080/mqtt",
    "wss://broker.hivemq.com:8000/mqtt",
    "ws://broker.emqx.io:8000/mqtt",
  ];
  const TOPICS = {
    telemetry: "factory/workshop/telemetry",
    cmd: "factory/workshop/cmd",
    order: "factory/gearbox/order",
    temp: "factory/gearbox/temp",
    alarm: "factory/alarm",
  };

  function TwinMQTT() {
    this.client = null;
    this.mode = "sim";
    this.handlers = [];
    this.statusFn = null;
  }
  TwinMQTT.prototype.onMessage = function (cb) { this.handlers.push(cb); };
  TwinMQTT.prototype.setStatus = function (fn) { this.statusFn = fn; };
  TwinMQTT.prototype._notify = function (status) { if (this.statusFn) this.statusFn(status); };
  TwinMQTT.prototype._dispatch = function (topic, data) {
    this.handlers.forEach(function (cb) { cb(topic, data); });
  };

  TwinMQTT.prototype.connect = function (timeoutMs) {
    const self = this;
    if (timeoutMs === undefined) timeoutMs = 6000;
    if (typeof global.mqtt === "undefined") {
      this._fallback("mqtt.js 未加载（离线）");
      return Promise.resolve();
    }
    let idx = 0;
    return new Promise(function (resolve) {
      function tryNext() {
        if (idx >= CANDIDATES.length) {
          self._fallback("公共 broker 均不可达");
          resolve();
          return;
        }
        self._try(CANDIDATES[idx++], timeoutMs, function (ok) {
          if (ok) resolve(); else tryNext();
        });
      }
      tryNext();
    });
  };

  TwinMQTT.prototype._try = function (url, timeoutMs, done) {
    const self = this;
    let settled = false;
    const timer = setTimeout(function () {
      if (!settled) { settled = true; try { client.end(true); } catch (e) {} done(false); }
    }, timeoutMs);
    let client;
    try {
      client = global.mqtt.connect(url, {
        clientId: "twin_" + Math.random().toString(16).slice(2, 10),
        reconnectPeriod: 5000,
        connectTimeout: 4000,
      });
    } catch (e) {
      clearTimeout(timer);
      done(false);
      return;
    }
    client.on("connect", function () {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      self.client = client;
      self.mode = "mqtt";
      client.subscribe("factory/#");
      client.on("message", function (topic, payload) {
        let data;
        try { data = JSON.parse(payload.toString()); } catch (e) { data = payload.toString(); }
        self._dispatch(topic, data);
      });
      self._notify({ mode: "mqtt", text: "MQTT：已连接 " + url });
      done(true);
    });
    client.on("error", function () {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      try { client.end(true); } catch (e) {}
      done(false);
    });
  };

  TwinMQTT.prototype._fallback = function (reason) {
    this.mode = "sim";
    this._notify({ mode: "sim", text: "MQTT：本地模拟模式（" + reason + "）" });
  };

  TwinMQTT.prototype.publish = function (topic, payload) {
    const text = JSON.stringify(payload);
    if (this.mode === "mqtt" && this.client) {
      this.client.publish(topic, text);
    } else if (this.mode === "sim") {
      const self = this;
      setTimeout(function () { self._dispatch(topic, payload); }, 0);
    }
    return text;
  };

  TwinMQTT.prototype.end = function () {
    if (this.client) { try { this.client.end(); } catch (e) {} }
  };

  global.TwinMQTT = TwinMQTT;
  global.MQTT_TOPICS = TOPICS;
})(window);