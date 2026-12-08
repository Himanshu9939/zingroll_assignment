import { useEffect, useRef, useState } from "react";
import {
  Eye,
  Heart,
  Pause,
  Play,
  Repeat,
  Volume2,
  VolumeX,
} from "lucide-react";

function formatCompact(num) {
  if (num >= 1_000_000) return `${(num / 1_000_000).toFixed(1)}M`;
  if (num >= 1_000) return `${(num / 1_000).toFixed(1)}K`;
  return String(num);
}

function getInitials(name, handle) {
  const source = (name || handle || "ZR").replace(/^@/, "").trim();
  const parts = source.split(/\s+/);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

export default function VideoCard({
  item,
  index,
  isActive,
  isMuted,
  onToggleMute,
  onVideoVisible,
  onLikeToggle,
  isLiked,
}) {
  const videoRef = useRef(null);
  const cardRef = useRef(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [showPlayOverlay, setShowPlayOverlay] = useState(false);
  const [hasError, setHasError] = useState(false);

  const { video, cycle, positionInCycle, totalCount } = item;

  // Observe card visibility to trigger active state
  useEffect(() => {
    const el = cardRef.current;
    if (!el) return;

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting && entry.intersectionRatio >= 0.65) {
            onVideoVisible(index, video.id);
          }
        });
      },
      { threshold: [0.65] }
    );

    observer.observe(el);
    return () => observer.disconnect();
  }, [index, video.id, onVideoVisible]);

  // Play or pause when active state changes
  useEffect(() => {
    const vid = videoRef.current;
    if (!vid) return;

    if (isActive) {
      vid.currentTime = 0;
      const playPromise = vid.play();
      if (playPromise && typeof playPromise.catch === "function") {
        playPromise
          .then(() => setIsPlaying(true))
          .catch(() => setIsPlaying(false));
      }
    } else {
      vid.pause();
      setIsPlaying(false);
    }
  }, [isActive]);

  // Sync mute state
  useEffect(() => {
    if (videoRef.current) {
      videoRef.current.muted = isMuted;
    }
  }, [isMuted]);

  const handleTogglePlay = () => {
    const vid = videoRef.current;
    if (!vid) return;

    if (vid.paused) {
      vid.play().then(() => setIsPlaying(true)).catch(() => {});
    } else {
      vid.pause();
      setIsPlaying(false);
    }

    setShowPlayOverlay(true);
    setTimeout(() => setShowPlayOverlay(false), 550);
  };

  const handleTimeUpdate = () => {
    const vid = videoRef.current;
    if (!vid || !vid.duration) return;
    setProgress((vid.currentTime / vid.duration) * 100);
  };

  return (
    <section
      ref={cardRef}
      data-index={index}
      className="video-card"
      aria-label={video.title}
    >
      <div className="video-stage" onClick={handleTogglePlay}>
        {hasError ? (
          <div className="video-fallback">
            <p>Unable to load video stream.</p>
            <button
              type="button"
              className="retry-btn"
              onClick={(e) => {
                e.stopPropagation();
                setHasError(false);
                videoRef.current?.load();
              }}
            >
              Retry
            </button>
          </div>
        ) : (
          <video
            ref={videoRef}
            className="video-player"
            src={video.video_url}
            poster={video.thumbnail_url || undefined}
            playsInline
            loop
            muted={isMuted}
            preload={isActive ? "auto" : "metadata"}
            onTimeUpdate={handleTimeUpdate}
            onError={() => setHasError(true)}
          />
        )}

        {/* Center Play/Pause feedback */}
        {(showPlayOverlay || !isPlaying) && !hasError && (
          <div className={`play-indicator ${showPlayOverlay ? "animate-pop" : ""}`}>
            {isPlaying ? <Pause size={34} /> : <Play size={34} fill="currentColor" />}
          </div>
        )}

        {/* Top-left cycle & position pill */}
        <div className="video-top-badges" onClick={(e) => e.stopPropagation()}>
          <span className="pill-badge">
            {positionInCycle}/{totalCount}
          </span>
          {cycle > 1 && (
            <span className="pill-badge loop-pill" title="Looped back to top">
              <Repeat size={12} /> Loop #{cycle}
            </span>
          )}
        </div>

        {/* Bottom gradient + metadata */}
        <div className="video-overlay-bottom" onClick={(e) => e.stopPropagation()}>
          <div className="video-meta">
            <div className="creator-row">
              <div className="avatar-circle">
                {getInitials(video.creator_name, video.creator_handle)}
              </div>
              <div>
                <div className="creator-handle">{video.creator_handle}</div>
                {video.creator_name && (
                  <div className="creator-name">{video.creator_name}</div>
                )}
              </div>
            </div>

            <h2 className="video-title">{video.title}</h2>
            {video.description && (
              <p className="video-desc">{video.description}</p>
            )}

            {Array.isArray(video.tags) && video.tags.length > 0 && (
              <div className="video-tags">
                {video.tags.map((tag) => (
                  <span key={tag} className="tag-chip">
                    #{tag}
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Right action rail */}
          <div className="action-rail">
            <button
              type="button"
              className={`rail-btn ${isLiked ? "liked" : ""}`}
              onClick={() => onLikeToggle(video.id)}
              aria-label={isLiked ? "Unlike video" : "Like video"}
            >
              <span className="rail-icon">
                <Heart
                  size={24}
                  fill={isLiked ? "#ff2d55" : "none"}
                  color={isLiked ? "#ff2d55" : "#ffffff"}
                />
              </span>
              <span className="rail-count">{formatCompact(video.likes_count)}</span>
            </button>

            <div className="rail-stat" title="Views">
              <span className="rail-icon">
                <Eye size={22} />
              </span>
              <span className="rail-count">{formatCompact(video.views_count)}</span>
            </div>

            <button
              type="button"
              className="rail-btn"
              onClick={onToggleMute}
              aria-label={isMuted ? "Unmute" : "Mute"}
            >
              <span className="rail-icon">
                {isMuted ? <VolumeX size={22} /> : <Volume2 size={22} />}
              </span>
              <span className="rail-count">{isMuted ? "Muted" : "Sound"}</span>
            </button>
          </div>
        </div>

        {/* Thin progress bar at bottom */}
        <div className="progress-track">
          <div className="progress-fill" style={{ width: `${progress}%` }} />
        </div>
      </div>
    </section>
  );
}
