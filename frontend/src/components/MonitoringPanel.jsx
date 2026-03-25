export default function MonitoringPanel({ traces, message }) {
  return (
    <section className="card">
      <h2>Monitoring Panel</h2>
      <p>
        <strong>Action:</strong> {message || "No action yet."}
      </p>
      <div className="trace-list">
        {traces.length === 0 && <p className="muted">No agent traces yet.</p>}
        {traces.map((trace, index) => (
          <article key={`${trace.agent}-${index}`} className="trace-item">
            <h3>{trace.agent}</h3>
            <pre>{JSON.stringify(trace.output, null, 2)}</pre>
          </article>
        ))}
      </div>
    </section>
  );
}
