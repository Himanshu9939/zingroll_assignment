import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowUp, Loader2, RefreshCw, Shuffle } from "lucide-react";
import VideoCard from "./components/VideoCard";
import { fetchFeed, recordVideoView, toggleVideoLike } from "./api/feedApi";

const PAGE_SIZE = 5;

export default function App() {
  const [items, setItems] = useState([]);
  const [seed, setSeed] = useState("");
  const [nextPage, setNextPage] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const [activeIndex, setActiveIndex] = useState(0);
  const [isMuted, setIsMuted] = useState(true);
  const [isLoading, setIsLoading] = useState(true);
  const [isFetchingMore, setIsFetchingMore] = useState(false);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [likedIds, setLikedIds] = useState(() => new Set());

  const feedContainerRef = useRef(null);
  const viewedInCycleRef = useRef(new Set());
  const toastTimerRef = useRef(null);

  const showToast = useCallback((message) => {
    setToast(message);
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setToast(""), 2400);
  }, []);

  const mapPageResults = (data) => {
    const startOffset = (data.effective_page - 1) * data.page_size;
    return data.results.map((video, idx) => ({
      instanceKey: `${data.seed}-c${data.cycle}-p${data.page}-${video.id}-${idx}`,
      video,
      cycle: data.cycle,
      positionInCycle: startOffset + idx + 1,
      totalCount: data.total_count,
    }));
  };

  // Load initial shuffled feed (omits seed so backend generates a fresh shuffle)
  const loadFreshFeed = useCallback(async () => {
    setIsLoading(true);
    setError("");
    viewedInCycleRef.current.clear();

    try {
      const data = await fetchFeed({ page: 1, pageSize: PAGE_SIZE });
      setSeed(data.seed);
      setTotalCount(data.total_count);
      setNextPage(data.next_page || 2);
      setItems(mapPageResults(data));
      setActiveIndex(0);

      if (feedContainerRef.current) {
        feedContainerRef.current.scrollTo({ top: 0, behavior: "instant" });
      }
      showToast("Shuffled new feed");
    } catch (err) {
      setError(err.message || "Failed to load video feed.");
    } finally {
      setIsLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadFreshFeed();
  }, [loadFreshFeed]);

  // Fetch next page (automatically loops back to page 1 when catalog ends)
  const loadNextPage = useCallback(async () => {
    if (isFetchingMore || isLoading || !seed || totalCount === 0) return;

    setIsFetchingMore(true);
    try {
      const data = await fetchFeed({ seed, page: nextPage, pageSize: PAGE_SIZE });
      setNextPage(data.next_page || nextPage + 1);
      setItems((prev) => [...prev, ...mapPageResults(data)]);

      if (data.looped && data.effective_page === 1) {
        showToast(`Looped back to top • Cycle #${data.cycle}`);
      }
    } catch (err) {
      showToast("Could not load next videos");
    } finally {
      setIsFetchingMore(false);
    }
  }, [isFetchingMore, isLoading, seed, totalCount, nextPage, showToast]);

  // Trigger prefetch when user approaches the end of currently loaded videos
  const handleVideoVisible = useCallback(
    (index, videoId) => {
      setActiveIndex(index);

      if (!viewedInCycleRef.current.has(`${index}-${videoId}`)) {
        viewedInCycleRef.current.add(`${index}-${videoId}`);
        recordVideoView(videoId).then((res) => {
          if (res && typeof res.views_count === "number") {
            setItems((prev) =>
              prev.map((entry) =>
                entry.video.id === videoId
                  ? { ...entry, video: { ...entry.video, views_count: res.views_count } }
                  : entry
              )
            );
          }
        });
      }

      if (index >= items.length - 2) {
        loadNextPage();
      }
    },
    [items.length, loadNextPage]
  );

  const handleLikeToggle = useCallback(
    async (videoId) => {
      const alreadyLiked = likedIds.has(videoId);
      const action = alreadyLiked ? "unlike" : "like";

      setLikedIds((prev) => {
        const next = new Set(prev);
        if (alreadyLiked) next.delete(videoId);
        else next.add(videoId);
        return next;
      });

      setItems((prev) =>
        prev.map((entry) =>
          entry.video.id === videoId
            ? {
                ...entry,
                video: {
                  ...entry.video,
                  likes_count: Math.max(
                    0,
                    entry.video.likes_count + (alreadyLiked ? -1 : 1)
                  ),
                },
              }
            : entry
        )
      );

      try {
        const updated = await toggleVideoLike(videoId, action);
        setItems((prev) =>
          prev.map((entry) =>
            entry.video.id === videoId
              ? { ...entry, video: { ...entry.video, likes_count: updated.likes_count } }
              : entry
          )
        );
      } catch {
        // Keep optimistic UI or ignore transient network error
      }
    },
    [likedIds]
  );

  const scrollToTop = () => {
    feedContainerRef.current?.scrollTo({ top: 0, behavior: "smooth" });
  };

  // Keyboard shortcuts for desktop testing (ArrowUp / ArrowDown / M)
  useEffect(() => {
    const onKeyDown = (e) => {
      const container = feedContainerRef.current;
      if (!container) return;

      if (e.key === "ArrowDown") {
        e.preventDefault();
        container.scrollBy({ top: container.clientHeight, behavior: "smooth" });
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        container.scrollBy({ top: -container.clientHeight, behavior: "smooth" });
      } else if (e.key.toLowerCase() === "m") {
        setIsMuted((prev) => !prev);
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <div className="app-shell">
      <div className="phone-frame">
        {/* Top floating header */}
        <header className="feed-header">
          <div className="brand">
            <span className="brand-dot" />
            <span>For You</span>
          </div>

          <div className="header-actions">
            {activeIndex > 0 && (
              <button
                type="button"
                className="header-btn"
                onClick={scrollToTop}
                title="Back to top"
              >
                <ArrowUp size={15} />
                <span>Top</span>
              </button>
            )}
            <button
              type="button"
              className="header-btn shuffle-btn"
              onClick={loadFreshFeed}
              disabled={isLoading}
              title="Refresh & shuffle feed"
            >
              <Shuffle size={15} />
              <span>Shuffle</span>
            </button>
          </div>
        </header>

        {/* Toast notification */}
        {toast && <div className="toast-banner">{toast}</div>}

        {/* Main vertical snap-scroll feed */}
        {isLoading ? (
          <div className="center-state">
            <Loader2 className="spin" size={34} />
            <p>Shuffling your feed...</p>
          </div>
        ) : error ? (
          <div className="center-state">
            <p className="error-text">{error}</p>
            <button type="button" className="retry-btn" onClick={loadFreshFeed}>
              <RefreshCw size={16} /> Try Again
            </button>
          </div>
        ) : items.length === 0 ? (
          <div className="center-state">
            <p>No videos found in the database.</p>
          </div>
        ) : (
          <main ref={feedContainerRef} className="feed-scroller">
            {items.map((item, idx) => (
              <VideoCard
                key={item.instanceKey}
                item={item}
                index={idx}
                isActive={idx === activeIndex}
                isMuted={isMuted}
                onToggleMute={() => setIsMuted((m) => !m)}
                onVideoVisible={handleVideoVisible}
                onLikeToggle={handleLikeToggle}
                isLiked={likedIds.has(item.video.id)}
              />
            ))}
          </main>
        )}
      </div>
    </div>
  );
}
