export default function ChatPanel({ history }) {
  return (
    <section className="card">
      <h2>Agent Interaction</h2>
      <div className="chat-list">
        {history.length === 0 && <p className="muted">No interactions yet.</p>}
        {history.map((item, index) => (
          <article key={`${item.eventId}-${index}`} className="chat-item">
            <p>
              <strong>Event:</strong> {item.eventId}
            </p>
            <p>
              <strong>Status:</strong> {item.status}
            </p>
            <p>{item.message}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
