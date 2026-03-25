export default function StatusCard({ decision }) {
  const status = decision?.status || "UNKNOWN";
  const confidence = decision?.confidence ?? 0;
  const reason = decision?.reason || "No decision yet.";

  return (
    <section className={`card status-card ${status === "ALERT" ? "is-alert" : "is-normal"}`}>
      <h2>Decision</h2>
      <p className="status-pill">{status}</p>
      <p>
        <strong>Confidence:</strong> {Number(confidence).toFixed(2)}
      </p>
      <p>
        <strong>Reason:</strong> {reason}
      </p>
    </section>
  );
}
