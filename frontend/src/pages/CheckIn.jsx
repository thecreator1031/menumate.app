import { useEffect, useState } from "react";
import { Send, CheckCircle2 } from "lucide-react";
import Navbar from "../components/Navbar";
import CheckInCard from "../components/CheckInCard";
import { api, MEAL_CATEGORIES, WEEKS } from "../api";
import { useAuth } from "../AuthContext";

const CATEGORY_LABELS = {
  staple: "Daily staples",
  breakfast: "Breakfast",
  lunch: "Lunch",
  snacks: "Snacks",
  dinner: "Dinner",
  dessert: "Dessert",
};

const CATEGORY_ORDER = ["staple", ...MEAL_CATEGORIES];

export default function CheckIn() {
  const { user } = useAuth();
  const [menu, setMenu] = useState([]);
  const [checkins, setCheckins] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [feedback, setFeedback] = useState("");
  const [feedbackStatus, setFeedbackStatus] = useState("idle"); // idle | sending | sent

  useEffect(() => {
    Promise.all([
      api.getMenu(WEEKS.SERVED),
      api.getStaples(),
      api.getCheckins(user.id),
    ])
      .then(([served, staples, checkinData]) => {
        setMenu([...served, ...staples]);
        const map = {};
        checkinData.forEach((c) => {
          map[c.menu_item_id] = c;
        });
        setCheckins(map);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [user.id]);

  const handleCheckIn = async (menuItemId) => {
    const record = await api.checkIn(user.id, menuItemId);
    setCheckins((prev) => ({ ...prev, [menuItemId]: record }));
  };

  const handleRate = async (menuItemId, rating, wasteFlag) => {
    const record = await api.rate(user.id, menuItemId, rating, wasteFlag);
    setCheckins((prev) => ({ ...prev, [menuItemId]: record }));
  };

  const handleFeedbackSubmit = async (e) => {
    e.preventDefault();
    if (!feedback.trim()) return;
    setFeedbackStatus("sending");
    try {
      await api.submitFeedback(user.id, feedback.trim());
      setFeedback("");
      setFeedbackStatus("sent");
    } catch (err) {
      setError(err.message);
      setFeedbackStatus("idle");
    }
  };

  const grouped = menu.reduce((acc, item) => {
    acc[item.category] = acc[item.category] || [];
    acc[item.category].push(item);
    return acc;
  }, {});

  if (loading) {
    return (
      <div className="min-h-screen">
        <Navbar />
        <div className="flex min-h-[60vh] items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-surface-border border-t-accent-400" />
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen">
      <Navbar />

      <div className="mx-auto max-w-4xl px-6 py-10">
        <h1 className="font-display text-3xl font-semibold text-ash-100">
          This week's meals
        </h1>
        <p className="mt-1 text-sm text-ash-400">
          Check in when you collect your plate, then rate it afterwards.
        </p>

        {error && (
          <p className="mt-4 rounded-lg border border-coral-400/30 bg-coral-400/10 px-3 py-2 text-sm text-coral-400">
            {error}
          </p>
        )}

        <div className="mt-8 space-y-8">
          {CATEGORY_ORDER.filter((cat) => grouped[cat]).map((category) => (
            <div key={category}>
              <h2 className="mb-3 font-display text-sm font-semibold uppercase tracking-wide text-ash-500">
                {CATEGORY_LABELS[category] || category}
              </h2>
              <div className="space-y-3">
                {grouped[category].map((item) => (
                  <CheckInCard
                    key={item.id}
                    item={item}
                    checkin={checkins[item.id]}
                    onCheckIn={handleCheckIn}
                    onRate={handleRate}
                  />
                ))}
              </div>
            </div>
          ))}
        </div>

        <div className="mt-10 rounded-2xl border border-surface-border bg-surface p-5">
          <h2 className="font-display text-sm font-semibold uppercase tracking-wide text-ash-500">
            Suggestions for the mess
          </h2>
          <p className="mt-1 text-sm text-ash-400">
            Anything else you'd like to tell the mess committee? It goes
            straight to the admin dashboard.
          </p>
          <form onSubmit={handleFeedbackSubmit} className="mt-3 flex flex-col gap-3 sm:flex-row">
            <input
              value={feedback}
              onChange={(e) => {
                setFeedback(e.target.value);
                if (feedbackStatus === "sent") setFeedbackStatus("idle");
              }}
              placeholder="e.g. Could we get more Jain options at dinner?"
              className="flex-1 rounded-xl border border-surface-border bg-surface-raised px-4 py-2.5 text-sm text-ash-100 placeholder:text-ash-500 focus:border-accent-400"
            />
            <button
              type="submit"
              disabled={feedbackStatus === "sending" || !feedback.trim()}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-accent-400 px-4 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-accent-200 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {feedbackStatus === "sent" ? <CheckCircle2 size={16} /> : <Send size={16} />}
              {feedbackStatus === "sending" ? "Sending…" : feedbackStatus === "sent" ? "Sent" : "Send"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
