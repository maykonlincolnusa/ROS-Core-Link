export default function LogStream({ logs }) {
  return (
    <section className="card">
      <h2>Real-time Logs</h2>
      <div className="log-list">
        {logs.length === 0 && <p className="muted">Awaiting logs...</p>}
        {logs.map((item, index) => (
          <div className="log-entry" key={`${item.timestamp}-${index}`}>
            <div className="log-head">
              <span>{item.level}</span>
              <span>{new Date(item.timestamp).toLocaleTimeString()}</span>
            </div>
            <p>{item.message}</p>
            <pre>{JSON.stringify(item.context || {}, null, 2)}</pre>
          </div>
        ))}
      </div>
    </section>
  );
}
