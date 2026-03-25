import { useEffect, useMemo, useState } from "react";
import { apiPost, getLogsSocketUrl } from "./api/client";
import CommandInput from "./components/CommandInput";
import StatusCard from "./components/StatusCard";
import MonitoringPanel from "./components/MonitoringPanel";
import LogStream from "./components/LogStream";
import ChatPanel from "./components/ChatPanel";

const INITIAL_DECISION = { status: "NORMAL", confidence: 0, reason: "No events processed yet." };

export default function App() {
  const [loading, setLoading] = useState(false);
  const [decision, setDecision] = useState(INITIAL_DECISION);
  const [traces, setTraces] = useState([]);
  const [message, setMessage] = useState("");
  const [logs, setLogs] = useState([]);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    const socket = new WebSocket(getLogsSocketUrl());
    socket.onmessage = (event) => {
      const item = JSON.parse(event.data);
      setLogs((previous) => [item, ...previous].slice(0, 120));
    };
    socket.onerror = () => {
      setLogs((previous) => [
        {
          timestamp: new Date().toISOString(),
          level: "ERROR",
          message: "WebSocket connection failed.",
          context: {}
        },
        ...previous
      ]);
    };
    return () => {
      socket.close();
    };
  }, []);

  async function handleSubmit(command) {
    setLoading(true);
    setError("");
    try {
      const result = await apiPost("/analyze", command);
      const payload = result.data;
      setDecision(payload.decision);
      setTraces(payload.traces || []);
      setMessage(payload.message || "");
      setHistory((previous) => [
        { eventId: payload.event_id, status: payload.decision.status, message: payload.message },
        ...previous
      ].slice(0, 50));
    } catch (err) {
      setError(err.message || "Request failed");
    } finally {
      setLoading(false);
    }
  }

  const indicators = useMemo(
    () => [
      { label: "Backend", value: error ? "DOWN" : "UP" },
      { label: "Decision", value: decision.status },
      { label: "Confidence", value: Number(decision.confidence).toFixed(2) }
    ],
    [decision, error]
  );

  return (
    <main className="layout">
      <header className="hero">
        <h1>AI Monitoring Platform</h1>
        <p>Frontend - API - LangChain Multi-Agent - Decision Engine</p>
      </header>

      <section className="indicator-row">
        {indicators.map((item) => (
          <div className="indicator" key={item.label}>
            <span>{item.label}</span>
            <strong>{item.value}</strong>
          </div>
        ))}
      </section>

      {error && <div className="error-banner">Request error: {error}</div>}

      <section className="grid">
        <CommandInput onSubmit={handleSubmit} loading={loading} />
        <StatusCard decision={decision} />
        <MonitoringPanel traces={traces} message={message} />
        <ChatPanel history={history} />
        <LogStream logs={logs} />
      </section>
    </main>
  );
}
