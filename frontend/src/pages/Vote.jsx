import { useEffect, useMemo, useState } from "react";
import { Clock, Users } from "lucide-react";
import Navbar from "../components/Navbar";
import VoteCard from "../components/VoteCard";
import CountdownTimer from "../components/CountdownTimer";
import DietBadge from "../components/DietBadge";
import { getFoodIcon } from "../foodIcons";
import { api, MEAL_CATEGORIES, WEEKS } from "../api";
import { useAuth } from "../AuthContext";

const CATEGORY_LABELS = {
  breakfast: "Breakfast",
  lunch: "Lunch",
  snacks: "Snacks",
  dinner: "Dinner",
  dessert: "Dessert",
};

export default function Vote() {
  const { user } = useAuth();
  const [status, setStatus] = useState(null);
  const [activeCategory, setActiveCategory] = useState(MEAL_CATEGORIES[0]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .getVoteStatus(user.id, WEEKS.VOTING)
      .then((data) => {
        setStatus(data);
        const firstWithItems = MEAL_CATEGORIES.find((cat) =>
          data.items.some((item) => item.category === cat)
        );
        setActiveCategory(firstWithItems || MEAL_CATEGORIES[0]);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [user.id]);

  const itemsByCategory = useMemo(() => {
    if (!status) return {};
    return status.items.reduce((acc, item) => {
      acc[item.category] = acc[item.category] || [];
      acc[item.category].push(item);
      return acc;
    }, {});
  }, [status]);

  const handleToggle = async (item) => {
    try {
      const result = await api.toggleVote(user.id, item.id, status.week);
      setStatus((prev) => {
        const prevMyVotes = prev.items.filter((i) => i.voted_by_me).length;
        const newItems = prev.items.map((i) =>
          i.id === item.id
            ? { ...i, total_votes: result.total_votes, voted_by_me: result.voted_by_me }
            : i
        );
        const newMyVotes = newItems.filter((i) => i.voted_by_me).length;

        let participantsDelta = 0;
        if (prevMyVotes === 0 && newMyVotes > 0) participantsDelta = 1;
        if (prevMyVotes > 0 && newMyVotes === 0) participantsDelta = -1;

        return {
          ...prev,
          items: newItems,
          total_participants: prev.total_participants + participantsDelta,
        };
      });
    } catch (err) {
      setError(err.message);
    }
  };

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

  const votingClosed = new Date(status.voting_closes_at).getTime() <= Date.now();

  return (
    <div className="min-h-screen">
      <Navbar />

      <div className="mx-auto max-w-5xl px-6 py-10">
        <div className="text-center">
          <h1 className="font-display text-3xl font-semibold text-ash-100 sm:text-4xl">
            Vote on next week's menu
          </h1>
          <p className="mt-2 text-sm text-ash-400">
            Tap the heart on dishes you'd love to see — every vote shapes
            week {status.week}'s menu.
          </p>
          <div className="mt-3 flex justify-center">
            <DietBadge tag={user.dietary_pref} />
          </div>
        </div>

        {error && (
          <p className="mt-4 rounded-lg border border-coral-400/30 bg-coral-400/10 px-3 py-2 text-sm text-coral-400">
            {error}
          </p>
        )}

        <div className="mt-6 flex flex-col gap-3 rounded-2xl border border-surface-border bg-surface p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2 text-sm text-ash-400">
            <Clock size={16} className="text-accent-400" />
            <span>Voting ends in</span>
            <CountdownTimer target={status.voting_closes_at} />
          </div>
          <div className="flex items-center gap-2 text-sm text-ash-400">
            <Users size={16} className="text-accent-400" />
            <span>Total participants</span>
            <span className="font-mono font-semibold text-ash-100">
              {status.total_participants} / {status.total_students}
            </span>
          </div>
        </div>

        {/* Category tabs */}
        <div className="mt-6 flex flex-wrap gap-2">
          {MEAL_CATEGORIES.filter((cat) => itemsByCategory[cat]?.length).map((cat) => (
            <button
              key={cat}
              onClick={() => setActiveCategory(cat)}
              className={`rounded-full px-4 py-2 text-sm font-medium transition-colors ${
                activeCategory === cat
                  ? "bg-accent-400 text-ink"
                  : "border border-surface-border text-ash-400 hover:text-ash-100"
              }`}
            >
              {CATEGORY_LABELS[cat] || cat}
            </button>
          ))}
        </div>

        {/* Vote grid */}
        <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
          {(itemsByCategory[activeCategory] || []).map((item) => (
            <VoteCard
              key={item.id}
              item={item}
              onToggle={handleToggle}
              disabled={votingClosed}
            />
          ))}
        </div>

        {/* Daily staples */}
        <div className="mt-10 rounded-2xl border border-surface-border bg-surface/60 p-6">
          <h2 className="font-display text-sm font-semibold uppercase tracking-wide text-ash-500">
            Daily staples — always on the menu
          </h2>
          <p className="mt-1 text-sm text-ash-400">
            Whatever wins the vote, these are served every day so there's
            always something for everyone.
          </p>
          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {status.staples.map((item) => (
              <div
                key={item.id}
                className="flex items-center gap-3 rounded-xl border border-surface-border bg-surface p-3"
              >
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-raised text-lg">
                  {getFoodIcon(item)}
                </span>
                <span className="text-sm font-medium text-ash-100">{item.name}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-8 rounded-2xl border border-accent-400/20 bg-accent-400/5 p-4 text-center text-sm text-accent-400">
          Your vote helps choose the menu for everyone. Choose wisely!
        </div>
      </div>
    </div>
  );
}
