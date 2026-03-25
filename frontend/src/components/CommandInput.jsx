import { useState } from "react";

export default function CommandInput({ onSubmit, loading }) {
  const [text, setText] = useState("");
  const [zone, setZone] = useState("north_gate");
  const [score, setScore] = useState("0.22");

  const submit = async (event) => {
    event.preventDefault();
    if (!text.trim()) return;
    await onSubmit({
      text,
      context: {
        zone,
        sensor_score: Number(score)
      }
    });
    setText("");
  };

  return (
    <section className="card">
      <h2>Send Command/Event</h2>
      <form onSubmit={submit} className="command-form">
        <label>
          Event text
          <textarea
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder="Example: unauthorized person running near gate 4"
            rows={4}
          />
        </label>
        <div className="row">
          <label>
            Zone
            <input value={zone} onChange={(event) => setZone(event.target.value)} />
          </label>
          <label>
            Sensor score (0-1)
            <input
              value={score}
              onChange={(event) => setScore(event.target.value)}
              type="number"
              step="0.01"
              min="0"
              max="1"
            />
          </label>
        </div>
        <button type="submit" disabled={loading}>
          {loading ? "Processing..." : "Analyze"}
        </button>
      </form>
    </section>
  );
}
